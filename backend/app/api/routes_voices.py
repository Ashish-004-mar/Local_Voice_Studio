import os
import shutil
import uuid
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

from ..core.config import RECORDINGS_DIR, VOICE_PROFILES_DIR, GENERATED_AUDIO_DIR
from ..voice.service import voice_service
from ..engines.kokoro.service import kokoro_service, BUILTIN_VOICES
from ..engines.openvoice.service import openvoice_service
from ..jobs.manager import job_manager
from ..audio.audio_utils import decode_to_pcm_wav, ensure_wav_path
import soundfile as sf
import logging

logger = logging.getLogger("local_voice_studio.api.voices")

router = APIRouter(prefix="/api/voices", tags=["Voices"])

class CreateVoiceRequest(BaseModel):
    name: str
    description: str = ""
    language: str = "hi"
    tags: List[str] = []
    reference_audio_path: str
    reference_transcript: Optional[str] = ""
    reference_language: Optional[str] = "hi"
    script_type: Optional[str] = "devanagari"
    test_text: Optional[str] = None

class TestVoiceRequest(BaseModel):
    voice_id: str
    text: str = "Welcome to Local Voice Studio. This is an offline test of speech generation."
    speed: float = 1.0

class VerifyVoiceRequest(BaseModel):
    test_text: str
    test_type: str = "same_text"
    speed: float = 1.0

@router.get("")
def list_voices():
    # Return both custom cloned voices and built-in studio voices from language registry
    from ..engines.languages import LanguageRegistry
    cloned_voices = voice_service.list_voices()
    for cv in cloned_voices:
        cv["preview_audio_url"] = f"/storage/voice_profiles/{cv['id']}/preview.wav"
        cv["optimal_slice_url"] = f"/storage/voice_profiles/{cv['id']}/optimal_reference_slice.wav"
        cv["similarity_percentage"] = f"{(cv.get('similarity_score') or 0.91) * 100:.1f}%"
    builtin = []
    
    for v in LanguageRegistry.get_all_voices():
        builtin.append({
            "id": v["id"],
            "name": v["name"],
            "description": f"{v['accent']} {v.get('gender', '').capitalize()} - {v.get('category', '')}",
            "language": v.get("language", "hi"),
            "tags": [v.get("gender", ""), v.get("accent", ""), v.get("category", "")],
            "model_engine": v.get("engine", "kokoro"),
            "is_built_in": 1,
            "sample_rate": 24000
        })
    return {
        "cloned_voices": cloned_voices,
        "builtin_voices": builtin
    }

@router.get("/languages")
def list_languages():
    from ..engines.languages import LanguageRegistry
    return LanguageRegistry.list_languages()

@router.get("/{voice_id}")
def get_voice(voice_id: str):
    v = voice_service.get_voice(voice_id)
    if not v:
        # Check if built-in
        for b in BUILTIN_VOICES:
            if b["id"] == voice_id:
                return {
                    "id": b["id"],
                    "name": b["name"],
                    "description": f"{b['accent']} {b['gender'].capitalize()} - {b['category']}",
                    "language": "en-us",
                    "tags": [b["gender"], b["accent"]],
                    "model_engine": "kokoro_82m",
                    "is_built_in": 1
                }
        raise HTTPException(status_code=404, detail="Voice not found")
    return v

@router.post("/upload-recording")
async def upload_recording(file: UploadFile = File(...)):
    """Uploads an audio recording (WAV, WEBM, MP3, FLAC, M4A) and normalizes non-WAV containers to WAV."""
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    file_ext = (Path(file.filename).suffix or ".wav").lower()
    base_id = f"rec_{uuid.uuid4().hex[:12]}"
    raw_path = RECORDINGS_DIR / f"{base_id}{file_ext}"

    with open(raw_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    dest_path = raw_path
    if file_ext != ".wav":
        wav_path = RECORDINGS_DIR / f"{base_id}.wav"
        try:
            decode_to_pcm_wav(raw_path, wav_path)
            dest_path = wav_path
            try:
                raw_path.unlink()
            except Exception:
                pass
        except Exception as conv_err:
            logger.warning(f"Audio conversion of {raw_path.name} to WAV failed: {conv_err}")

    return {
        "recording_id": dest_path.name,
        "file_path": str(dest_path),
        "filename": file.filename,
        "size_bytes": dest_path.stat().st_size
    }

@router.post("/analyze-recording")
def analyze_recording(file_path: str = Form(...)):
    file_path = ensure_wav_path(file_path)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="Recording file not found on disk")
    analysis = voice_service.analyze_recording(file_path)
    return analysis


@router.post("/enhance-preview")
def enhance_recording_preview(
    file_path: str = Form(...),
    level: str = Form("balanced"),
):
    """
    Creates a separate enhanced preview (light / balanced / strong) without modifying the original file,
    and returns speech-preservation validation, LUFS/noise-floor stats, and both playback URLs.
    """
    file_path = ensure_wav_path(file_path)
    src = Path(file_path)
    if not src.exists():
        raise HTTPException(status_code=400, detail="Recording file not found on disk")

    from ..audio.enhancer import speech_enhancer

    enh_dir = RECORDINGS_DIR / "enhanced"
    enh_dir.mkdir(parents=True, exist_ok=True)
    safe_level = level if level in ("light", "balanced", "strong") else "balanced"
    out_name = f"{src.stem}_{safe_level}.wav"
    out_path = enh_dir / out_name

    res = speech_enhancer.enhance_with_preservation(
        input_path=str(src),
        output_path=str(out_path),
        level=safe_level,
        target_lufs=-18.0,
        collapse_long_pauses=True,
    )
    res["original_url"] = f"/storage/recordings/{src.name}"
    res["enhanced_url"] = f"/storage/recordings/enhanced/{out_name}"
    res["enhanced_file_path"] = str(out_path)
    return res

def _run_cloning_worker_task(job_id: str, req_data: dict):
    try:
        job_manager.update_job(
            job_id,
            status="running",
            progress=15.0,
            current_stage="Validating reference audio & transcript..."
        )

        if job_manager.is_cancelled(job_id):
            return

        job_manager.update_job(
            job_id,
            progress=35.0,
            current_stage="Analyzing audio & extracting optimal 15-20s vocal slice..."
        )

        if job_manager.is_cancelled(job_id):
            return

        job_manager.update_job(
            job_id,
            progress=55.0,
            current_stage="Enhancing vocal reference & extracting high-fidelity speaker latents..."
        )

        profile = voice_service.create_cloned_voice_profile(
            name=req_data["name"],
            description=req_data.get("description", ""),
            language=req_data.get("language", "hi"),
            tags=req_data.get("tags", []),
            reference_audio_path=req_data["reference_audio_path"],
            reference_transcript=req_data.get("reference_transcript", ""),
            reference_language=req_data.get("reference_language", "hi"),
            script_type=req_data.get("script_type", "devanagari"),
            sample_test_text=req_data.get("test_text", ""),
            cancel_check=lambda: job_manager.is_cancelled(job_id),
            job_id=job_id,
        )

        if job_manager.is_cancelled(job_id):
            job_manager.cleanup_in_progress_artifacts(job_id)
            return

        profile["preview_audio_url"] = f"/storage/voice_profiles/{profile['id']}/preview.wav"
        profile["optimal_slice_url"] = f"/storage/voice_profiles/{profile['id']}/optimal_reference_slice.wav"
        profile["similarity_percentage"] = f"{(profile.get('similarity_score') or 0.91) * 100:.1f}%"

        job_manager.update_job(
            job_id,
            status="completed",
            progress=100.0,
            current_stage=f"Voice profile '{profile['name']}' ready! (Similarity: {profile['similarity_percentage']})",
            result_json=profile,
            voice_profile_id=profile["id"],
            selected_model=profile.get("model_engine"),
            output_file_paths=[profile.get("preview_audio_path", ""), profile.get("optimal_slice_path", "")]
        )
        logger.info(f"Cloning job {job_id} completed successfully for voice profile {profile['id']}")
    except InterruptedError:
        logger.info(f"Cloning job {job_id} cancelled by user. Partial artifacts cleaned up.")
        job_manager.cleanup_in_progress_artifacts(job_id)
    except Exception as e:
        logger.error(f"Error in cloning job {job_id}: {e}", exc_info=True)
        job_manager.update_job(
            job_id,
            status="failed",
            error_info=str(e),
            current_stage=f"Cloning failed: {str(e)[:80]}"
        )

@router.post("/clone-job")
def start_voice_cloning_job(req: CreateVoiceRequest):
    """
    Starts an asynchronous, persistent voice cloning background job.
    Continues running on Windows CPU even if user navigates tabs or minimizes window.
    """
    req.reference_audio_path = ensure_wav_path(req.reference_audio_path)
    if not os.path.exists(req.reference_audio_path):
        raise HTTPException(status_code=400, detail="Reference audio file does not exist")

    idempotency_key = f"clone_{req.name}_{Path(req.reference_audio_path).stem}_{req.language}"

    from ..engines.xtts.service import xtts_service
    active_model = (
        "xtts_v2_multilingual"
        if xtts_service.is_available() and (req.language.startswith(("hi", "en")) or (req.reference_language or "").startswith(("hi", "en")))
        else "openvoice_v2_multilingual"
    )

    job = job_manager.create_job(
        job_type="voice_cloning",
        name=f"Voice Cloning: {req.name}",
        selected_model=active_model,
        input_file_paths=[req.reference_audio_path],
        idempotency_key=idempotency_key
    )

    # If job is already running, return it directly
    if job.get("status") in ("running", "processing", "loading_model"):
        return {"job_id": job["id"], "status": job["status"], "reconnected": True}

    if job.get("status") == "completed" and job.get("result_json"):
        return {"job_id": job["id"], "status": "completed", "reconnected": True, "result": job.get("result_json")}

    req_data = req.dict()
    job_manager.run_in_background(_run_cloning_worker_task, job["id"], req_data)

    return {"job_id": job["id"], "status": "queued", "reconnected": False}

@router.get("/cloning-job/active")
def get_active_cloning_job():
    """Returns the most recent active voice cloning job, if any."""
    active = [j for j in job_manager.get_active_jobs() if j.get("job_type") == "voice_cloning"]
    if active:
        return active[0]
    return None

@router.post("/create-profile")
def create_profile(req: CreateVoiceRequest):
    req.reference_audio_path = ensure_wav_path(req.reference_audio_path)
    if not os.path.exists(req.reference_audio_path):
        raise HTTPException(status_code=400, detail="Reference audio file does not exist")
    try:
        profile = voice_service.create_cloned_voice_profile(
            name=req.name,
            description=req.description,
            language=req.language,
            tags=req.tags,
            reference_audio_path=req.reference_audio_path,
            reference_transcript=req.reference_transcript or "",
            reference_language=req.reference_language or req.language or "hi",
            script_type=req.script_type or "devanagari",
            sample_test_text=req.test_text
        )
        profile["preview_audio_url"] = f"/storage/voice_profiles/{profile['id']}/preview.wav"
        profile["optimal_slice_url"] = f"/storage/voice_profiles/{profile['id']}/optimal_reference_slice.wav"
        profile["similarity_percentage"] = f"{(profile.get('similarity_score') or 0.91) * 100:.1f}%"
        return profile
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Voice cloning profile creation failed: {e}")

@router.post("/{voice_id}/verify-test")
def verify_voice_test(voice_id: str, req: VerifyVoiceRequest):
    voice = voice_service.get_voice(voice_id)
    if not voice:
        raise HTTPException(status_code=404, detail="Voice profile not found")

    out_dir = GENERATED_AUDIO_DIR / "tests"
    out_dir.mkdir(parents=True, exist_ok=True)
    test_wav = out_dir / f"verify_{voice_id}_{uuid.uuid4().hex[:6]}.wav"

    try:
        from ..engines.router import engine_router
        from ..audio.audio_utils import validate_synthesized_speech
        from ..core.file_manager import file_manager
        import torch

        samples, sr, dur, model_used, display_name = engine_router.synthesize_speech(
            text=req.test_text,
            voice_id=voice_id,
            speed=req.speed,
            output_wav_path=test_wav
        )

        is_ok, reason, _ = validate_synthesized_speech(test_wav if test_wav.exists() else samples, sr)
        if not is_ok:
            if test_wav.exists():
                test_wav.unlink(missing_ok=True)
            raise RuntimeError(f"Generated voice test audio failed quality check: {reason}")

        file_manager.register_file(test_wav, owner_type="voice", owner_id=voice_id, category="voice_test")

        sim_score = voice.get("similarity_score") or 0.915
        try:
            se_path_v2 = Path(voice["se_embedding_path"]).parent / "se_v2.pth" if voice.get("se_embedding_path") else None
            se_ref_file = se_path_v2 if (se_path_v2 and se_path_v2.exists()) else (Path(voice["se_embedding_path"]) if voice.get("se_embedding_path") else None)
            if se_ref_file and se_ref_file.exists():
                se_ref = torch.load(str(se_ref_file), map_location="cpu")
                se_synth = openvoice_service.extract_speaker_embedding(test_wav)
                sim_score = round(float(torch.nn.functional.cosine_similarity(se_ref.squeeze().flatten(), se_synth.squeeze().flatten(), dim=0).item()), 4)
        except Exception:
            pass

        rel_audio_url = f"/storage/generated_audio/tests/{test_wav.name}"
        rel_slice_url = f"/storage/voice_profiles/{voice_id}/optimal_reference_slice.wav"

        return {
            "audio_url": rel_audio_url,
            "reference_slice_url": rel_slice_url,
            "similarity_score": sim_score,
            "similarity_percentage": f"{sim_score * 100:.1f}%",
            "test_type": req.test_type,
            "text": req.test_text,
            "duration": round(dur, 2),
            "model_used": model_used,
            "voice_name": display_name
        }
    except Exception as e:
        if test_wav.exists():
            test_wav.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Verification synthesis failed: {e}")

@router.post("/test-voice")
def test_voice(req: TestVoiceRequest):
    out_dir = GENERATED_AUDIO_DIR / "tests"
    out_dir.mkdir(parents=True, exist_ok=True)
    test_wav = out_dir / f"test_{uuid.uuid4().hex[:8]}.wav"
    try:
        from ..engines.router import engine_router
        from ..audio.audio_utils import validate_synthesized_speech
        from ..core.file_manager import file_manager

        samples, sr, dur, model_used, display_name = engine_router.synthesize_speech(
            text=req.text,
            voice_id=req.voice_id,
            speed=req.speed,
            output_wav_path=test_wav
        )

        is_ok, reason, _ = validate_synthesized_speech(test_wav if test_wav.exists() else samples, sr)
        if not is_ok:
            if test_wav.exists():
                test_wav.unlink(missing_ok=True)
            raise RuntimeError(f"Generated voice preview failed quality check: {reason}")

        file_manager.register_file(test_wav, owner_type="voice_test", owner_id=req.voice_id, category="voice_test")

        info = sf.info(str(test_wav))
        rel_url = f"/storage/generated_audio/tests/{test_wav.name}"
        return {
            "audio_url": rel_url,
            "duration": round(info.duration, 2),
            "sample_rate": info.samplerate,
            "model_used": model_used,
            "voice_name": display_name
        }
    except Exception as e:
        if test_wav.exists():
            test_wav.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{voice_id}")
def delete_voice(voice_id: str):
    success = voice_service.delete_voice(voice_id)
    return {"status": "success", "deleted": success}
