import os
import shutil
import uuid
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from datetime import datetime

from ..core.config import STORAGE_DIR
from ..engines.whisper.service import whisper_service
from ..database.db import get_db_connection
from ..audio.audio_utils import ensure_wav_path

router = APIRouter(prefix="/api/transcribe", tags=["Transcription"])

@router.post("")
async def transcribe_audio(
    file: Optional[UploadFile] = File(None),
    audio_path: Optional[str] = Form(None),
    language: Optional[str] = Form(None),
    script_type: Optional[str] = Form("devanagari"),
    model_size: Optional[str] = Form(None)
):
    target_path = None
    if file:
        temp_dir = STORAGE_DIR / "cache" / "uploads"
        temp_dir.mkdir(parents=True, exist_ok=True)
        ext = Path(file.filename).suffix or ".wav"
        target_path = temp_dir / f"transcribe_{uuid.uuid4().hex[:8]}{ext}"
        with open(target_path, "wb") as buf:
            shutil.copyfileobj(file.file, buf)
    elif audio_path:
        target_path = Path(audio_path)

    if not target_path or not target_path.exists():
        raise HTTPException(status_code=400, detail="No valid audio file provided")

    target_path = Path(ensure_wav_path(target_path))

    # Fetch custom vocabulary hints from pronunciation dictionary
    vocabulary_hints = []
    try:
        with get_db_connection() as conn:
            rows = conn.execute("SELECT word, replacement FROM pronunciations WHERE enabled = 1;").fetchall()
            for r in rows:
                if r["word"]:
                    vocabulary_hints.append(r["word"])
                if r["replacement"] and r["replacement"] != r["word"]:
                    vocabulary_hints.append(r["replacement"])
    except Exception as e:
        pass

    try:
        # Pre-clean noisy mic recordings into a temporary WAV before ASR for much higher accuracy
        asr_input_path = str(target_path)
        temp_clean_asr = None
        try:
            from ..audio.enhancer import speech_enhancer, DEEPFILTER_EXE
            temp_clean_asr = STORAGE_DIR / "cache" / f"asr_clean_{uuid.uuid4().hex[:8]}.wav"
            temp_clean_asr.parent.mkdir(parents=True, exist_ok=True)
            if DEEPFILTER_EXE.exists():
                speech_enhancer.enhance_with_preservation(
                    str(target_path),
                    str(temp_clean_asr),
                    level="light",
                    target_lufs=-18.0,
                    collapse_long_pauses=False,
                )
            else:
                import librosa
                import soundfile as sf
                from ..voice.service import VoiceService
                y_asr, sr_asr = librosa.load(str(target_path), sr=16000, mono=True)
                y_clean = VoiceService.clean_reference_audio(y_asr, sr_asr)
                sf.write(str(temp_clean_asr), y_clean, sr_asr, subtype="PCM_16")
            asr_input_path = str(temp_clean_asr)
        except Exception:
            temp_clean_asr = None

        use_indicconformer = (
            model_size == "indicconformer_hi"
            or (not model_size and (language or "").lower() in ("hi", "hindi", "hin"))
        )

        if use_indicconformer:
            from ..engines.indicconformer.service import indicconformer_service
            if indicconformer_service.is_available():
                res = indicconformer_service.transcribe(
                    asr_input_path,
                    language=language or "hi",
                    script_type=script_type or "devanagari",
                )
            else:
                res = whisper_service.transcribe(
                    asr_input_path,
                    language=language,
                    script_type=script_type or "devanagari",
                    vocabulary_hints=vocabulary_hints,
                    model_size="small",
                )
        else:
            res = whisper_service.transcribe(
                asr_input_path,
                language=language,
                script_type=script_type or "devanagari",
                vocabulary_hints=vocabulary_hints,
                model_size=model_size
            )
        if temp_clean_asr and temp_clean_asr.exists():
            try:
                temp_clean_asr.unlink()
            except Exception:
                pass
        
        # Save into history
        now = datetime.now().isoformat()
        with get_db_connection() as conn:
            conn.execute("""
            INSERT INTO transcriptions (
                id, audio_path, language, text, srt_content, vtt_content, duration, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                f"tr_{uuid.uuid4().hex[:10]}",
                str(target_path),
                res["language"],
                res["text"],
                res["srt"],
                res["vtt"],
                res["duration"],
                now
            ))
            conn.commit()

        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}")
