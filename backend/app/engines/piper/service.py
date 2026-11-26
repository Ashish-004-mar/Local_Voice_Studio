import gc
import logging
import re
import time
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

import numpy as np
import soundfile as sf

from ...core.config import MODELS_DIR

logger = logging.getLogger(__name__)

PIPER_HINDI_VOICES: Dict[str, Dict] = {
    "piper_hi_pratham": {
        "model_rel": Path("piper/hi/hi_IN/pratham/medium/hi_IN-pratham-medium.onnx"),
        "name": "Pratham (Hindi Male - Crisp Documentary)",
        "gender": "male",
        "accent": "Hindi",
        "category": "Documentary / Serious",
    },
    "piper_hi_rohan": {
        "model_rel": Path("piper/hi/hi_IN/rohan/medium/hi_IN-rohan-medium.onnx"),
        "name": "Rohan (Hindi Male - Natural Storyteller)",
        "gender": "male",
        "accent": "Hindi",
        "category": "Conversational / Story",
    },
    "piper_hi_priyamvada": {
        "model_rel": Path("piper/hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium.onnx"),
        "name": "Priyamvada (Hindi Female - Clear Documentary)",
        "gender": "female",
        "accent": "Hindi",
        "category": "Documentary / News",
    },
}

# Map existing built-in Hindi voice IDs to fast, natural Piper Hindi voices
LEGACY_HINDI_TO_PIPER: Dict[str, str] = {
    "hm_omega": "piper_hi_pratham",
    "hi_doc_male": "piper_hi_pratham",
    "hm_psi": "piper_hi_rohan",
    "hf_alpha": "piper_hi_priyamvada",
    "hf_beta": "piper_hi_priyamvada",
    "hi_doc_female": "piper_hi_priyamvada",
}


class PiperService:
    """Fast CPU-native Piper ONNX TTS engine for crisp, zero-totla Hindi speech."""

    _instance = None

    def __init__(self):
        self._voices: Dict[str, object] = {}
        self.is_loaded = False

    @classmethod
    def get_instance(cls) -> "PiperService":
        if cls._instance is None:
            cls._instance = PiperService()
        return cls._instance

    def is_available(self) -> bool:
        return any((MODELS_DIR / cfg["model_rel"]).exists() for cfg in PIPER_HINDI_VOICES.values())

    def resolve_voice_id(self, voice: str) -> str:
        if voice in PIPER_HINDI_VOICES:
            return voice
        return LEGACY_HINDI_TO_PIPER.get(voice, "piper_hi_pratham")

    def load_model(self, voice_id: str = "piper_hi_pratham"):
        resolved = self.resolve_voice_id(voice_id)
        if resolved in self._voices:
            self.is_loaded = True
            return self._voices[resolved]

        cfg = PIPER_HINDI_VOICES[resolved]
        onnx_path = MODELS_DIR / cfg["model_rel"]
        if not onnx_path.exists():
            raise FileNotFoundError(f"Piper ONNX model missing: {onnx_path}")

        from piper import PiperVoice

        t0 = time.time()
        # Keep at most 2 Piper voices cached in RAM (~63 MB each) to stay lightweight
        if len(self._voices) >= 2:
            oldest_key = next(iter(self._voices))
            del self._voices[oldest_key]
            gc.collect()

        logger.info(f"Loading Piper ONNX voice '{resolved}' from {onnx_path}...")
        voice_obj = PiperVoice.load(str(onnx_path))
        self._voices[resolved] = voice_obj
        self.is_loaded = True
        logger.info(f"Piper voice '{resolved}' loaded in {time.time() - t0:.2f}s.")
        return voice_obj

    def unload_model(self):
        self._voices.clear()
        self.is_loaded = False
        gc.collect()
        logger.info("Piper ONNX voices unloaded from memory.")

    @staticmethod
    def _split_sentences(text: str, max_chars: int = 280) -> list[str]:
        parts = [s.strip() for s in re.split(r'(?<=[.!?।॥])\s+|\n+', text) if s.strip()]
        chunks: list[str] = []
        buf = ""
        for p in parts:
            if len(buf) + len(p) + 1 <= max_chars:
                buf = f"{buf} {p}".strip() if buf else p
            else:
                if buf:
                    chunks.append(buf)
                if len(p) <= max_chars:
                    buf = p
                else:
                    sub_parts = [sp.strip() for sp in re.split(r'(?<=[,;:])\s+', p) if sp.strip()]
                    sub_buf = ""
                    for sp in sub_parts:
                        if len(sub_buf) + len(sp) + 1 <= max_chars:
                            sub_buf = f"{sub_buf} {sp}".strip() if sub_buf else sp
                        else:
                            if sub_buf:
                                chunks.append(sub_buf)
                            sub_buf = sp
                    buf = sub_buf
        if buf:
            chunks.append(buf)
        return chunks or [text]

    @staticmethod
    def _clean_audio(audio: np.ndarray, sr: int) -> np.ndarray:
        if len(audio) == 0:
            return audio
        audio = audio.astype(np.float32)
        audio = audio - np.mean(audio)
        try:
            from scipy.signal import butter, filtfilt
            b, a = butter(2, 70.0 / (0.5 * sr), btype="highpass")
            if len(audio) > 32:
                audio = filtfilt(b, a, audio).astype(np.float32)
        except Exception:
            pass
        peak = float(np.max(np.abs(audio)))
        if peak > 1e-5:
            audio = audio * (0.89 / peak)
        return np.clip(audio, -0.98, 0.98).astype(np.float32)

    def synthesize(
        self,
        text: str,
        voice: str = "piper_hi_pratham",
        speed: float = 1.0,
        output_wav_path: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Tuple[np.ndarray, int, float]:
        clean_text = (text or "").strip()
        if not clean_text:
            sr = 22050
            silence = np.zeros(int(sr * 0.2), dtype=np.float32)
            if output_wav_path:
                sf.write(output_wav_path, silence, sr)
            return silence, sr, 0.2

        resolved = self.resolve_voice_id(voice)
        piper_voice = self.load_model(resolved)

        from ...transcription.normalizer import normalize_script, expand_hindi_numbers_and_acronyms

        deva_text = normalize_script(clean_text, target_script="devanagari", preserve_english=False)
        deva_text = expand_hindi_numbers_and_acronyms(deva_text)
        # Convert Devanagari danda to period with space so Piper pauses naturally
        deva_text = re.sub(r'[।॥]+', '.', deva_text)

        speed = max(0.5, min(2.0, float(speed)))
        length_scale = 1.0 / speed

        from piper.config import SynthesisConfig
        syn_cfg = SynthesisConfig(length_scale=length_scale)

        chunks = self._split_sentences(deva_text)
        total = len(chunks)
        sr = int(getattr(piper_voice.config, "sample_rate", 22050))
        pause_samples = int(sr * 0.18 / max(speed, 0.5))
        pause_arr = np.zeros(pause_samples, dtype=np.float32)

        t0 = time.time()
        audio_parts = []
        for idx, chunk in enumerate(chunks):
            if cancel_check and cancel_check():
                raise InterruptedError("Synthesis cancelled by user.")
            if progress_callback:
                pct = 5 + int((idx / max(total, 1)) * 90)
                progress_callback(pct, 100, f"Synthesizing Hindi chunk {idx + 1}/{total}...")

            chunk_floats = []
            for audio_chunk in piper_voice.synthesize(chunk, syn_config=syn_cfg):
                chunk_floats.append(audio_chunk.audio_float_array)
            if chunk_floats:
                audio_parts.append(np.concatenate(chunk_floats))
                if idx < total - 1:
                    audio_parts.append(pause_arr)

        if not audio_parts:
            final_audio = np.zeros(int(sr * 0.2), dtype=np.float32)
        else:
            final_audio = self._clean_audio(np.concatenate(audio_parts), sr)

        duration = len(final_audio) / float(sr)
        elapsed = time.time() - t0
        logger.info(
            f"Piper ({resolved}) generated {duration:.2f}s of Hindi audio in {elapsed:.2f}s "
            f"(RTF: {elapsed / max(duration, 0.01):.3f})"
        )

        if output_wav_path:
            Path(output_wav_path).parent.mkdir(parents=True, exist_ok=True)
            sf.write(output_wav_path, final_audio, sr)

        if progress_callback:
            progress_callback(100, 100, "Completed")

        return final_audio, sr, duration
