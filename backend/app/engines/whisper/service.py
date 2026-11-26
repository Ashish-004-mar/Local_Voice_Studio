import os
import time
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from ...core.config import MODELS_DIR
from ...transcription.normalizer import normalize_script, is_devanagari

logger = logging.getLogger(__name__)

def format_timestamp_srt(seconds: float) -> str:
    millis = int((seconds - int(seconds)) * 1000)
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

def format_timestamp_vtt(seconds: float) -> str:
    millis = int((seconds - int(seconds)) * 1000)
    seconds = int(seconds)
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"

class WhisperService:
    _instance = None

    def __init__(self):
        self.model = None
        self.model_size = "small"
        self.is_loaded = False

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = WhisperService()
        return cls._instance

    def load_model(self, model_size: str = "small"):
        if self.is_loaded and self.model is not None and self.model_size == model_size:
            return

        # Sequential RAM guard before loading larger Whisper models
        try:
            import psutil
            mem = psutil.virtual_memory()
            if mem.percent > 72.0 or model_size == "large-v3-turbo":
                from ..indicf5.service import indicf5_service
                from ..xtts.service import xtts_service
                if indicf5_service.is_loaded:
                    indicf5_service.unload_model()
                if xtts_service.is_loaded:
                    xtts_service.unload_model()
        except Exception:
            pass

        from faster_whisper import WhisperModel
        local_dir = MODELS_DIR / "whisper" / model_size
        model_source = str(local_dir) if (local_dir.exists() and (local_dir / "model.bin").exists()) else model_size
        logger.info(f"Loading Whisper {model_size} from {model_source} on CPU (int8)...")
        t0 = time.time()
        self.model = WhisperModel(model_source, device="cpu", compute_type="int8")
        self.model_size = model_size
        self.is_loaded = True
        logger.info(f"Whisper {model_size} loaded in {time.time()-t0:.2f}s.")

    def unload_model(self):
        self.model = None
        self.is_loaded = False
        import gc
        gc.collect()
        logger.info("Whisper model unloaded from memory.")

    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        script_type: str = "devanagari",
        vocabulary_hints: Optional[List[str]] = None,
        model_size: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Transcribes an audio file into plain text, SRT, and VTT subtitles with
        proper Hindi Devanagari script normalization and custom vocabulary guidance.
        """
        target_model_size = model_size or self.model_size
        if not self.is_loaded or self.model is None or self.model_size != target_model_size:
            self.load_model(target_model_size)

        t0 = time.time()
        logger.info(f"Transcribing {audio_path} (lang={language}, script={script_type})...")

        # Map language codes
        target_lang = language
        if language in ("hi", "hindi", "hin"):
            target_lang = "hi"
        elif language in ("en-in", "en_in", "indian_english"):
            target_lang = "en"
        elif language in ("auto", "", None):
            target_lang = None

        # Prepare initial prompt for vocabulary guidance and Devanagari biasing
        prompt_parts = []
        if target_lang == "hi" or script_type in ("devanagari", "mixed"):
            prompt_parts.append("यह हिंदी वार्तालाप और डॉक्यूमेंट्री नैरेशन है जिसे शुद्ध देवनागरी लिपि में लिखा गया है।")
        
        if vocabulary_hints and len(vocabulary_hints) > 0:
            prompt_parts.append("शब्दावली: " + ", ".join(vocabulary_hints[:30]))

        initial_prompt = " ".join(prompt_parts) if prompt_parts else None

        segments_gen, info = self.model.transcribe(
            str(audio_path),
            language=target_lang,
            task="transcribe",
            initial_prompt=initial_prompt,
            beam_size=1,
            best_of=1,
            word_timestamps=True
        )

        segments = list(segments_gen)
        elapsed = time.time() - t0

        plain_text_parts = []
        srt_lines = []
        vtt_lines = ["WEBVTT\n"]
        segments_data = []

        is_hindi_target = (target_lang == "hi") or (info.language == "hi")

        for idx, seg in enumerate(segments, start=1):
            raw_text = seg.text.strip()
            
            # Apply script normalization for Hindi / Indic transcriptions
            if is_hindi_target or script_type in ("devanagari", "mixed"):
                normalized_text = normalize_script(
                    raw_text,
                    target_script=script_type,
                    preserve_english=True,
                    custom_vocab=vocabulary_hints
                )
            else:
                normalized_text = raw_text

            plain_text_parts.append(normalized_text)
            
            srt_start = format_timestamp_srt(seg.start)
            srt_end = format_timestamp_srt(seg.end)
            srt_lines.append(f"{idx}\n{srt_start} --> {srt_end}\n{normalized_text}\n")

            vtt_start = format_timestamp_vtt(seg.start)
            vtt_end = format_timestamp_vtt(seg.end)
            vtt_lines.append(f"{idx}\n{vtt_start} --> {vtt_end}\n{normalized_text}\n")

            segments_data.append({
                "id": idx,
                "start": round(seg.start, 2),
                "end": round(seg.end, 2),
                "text": normalized_text,
                "raw_text": raw_text
            })

        full_text = " ".join(plain_text_parts).strip()
        srt_content = "\n".join(srt_lines)
        vtt_content = "\n".join(vtt_lines)

        logger.info(f"Transcription complete: {info.duration:.2f}s transcribed in {elapsed:.2f}s (lang: {info.language}).")

        return {
            "text": full_text,
            "language": info.language,
            "detected_language": info.language,
            "script_type": script_type,
            "language_probability": round(info.language_probability, 3),
            "duration": round(info.duration, 2),
            "segments": segments_data,
            "srt": srt_content,
            "vtt": vtt_content,
            "elapsed_seconds": round(elapsed, 2)
        }

whisper_service = WhisperService.get_instance()
