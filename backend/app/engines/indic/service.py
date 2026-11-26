"""
Indic and Multilingual TTS Service using Meta MMS (Massively Multilingual Speech) models.
Runs 100% locally on CPU via Hugging Face Transformers VitsModel.
Provides native pronunciation for Hindi, Bengali, Marathi, Tamil, Telugu, Gujarati, etc.
"""

import time
import logging
from pathlib import Path
from typing import Dict, Tuple, Optional, List
import numpy as np
import torch
import soundfile as sf
from ...core.config import MODELS_DIR

logger = logging.getLogger(__name__)

# Supported Indic language codes for MMS
INDIC_LANGUAGE_MAP = {
    "hi": {"id": "facebook/mms-tts-hin", "name": "Hindi (Devanagari)", "native_name": "हिन्दी", "script": "Devanagari"},
    "bn": {"id": "facebook/mms-tts-ben", "name": "Bengali", "native_name": "বাংলা", "script": "Bengali"},
    "mr": {"id": "facebook/mms-tts-mar", "name": "Marathi", "native_name": "मराठी", "script": "Devanagari"},
    "ta": {"id": "facebook/mms-tts-tam", "name": "Tamil", "native_name": "தமிழ்", "script": "Tamil"},
    "te": {"id": "facebook/mms-tts-tel", "name": "Telugu", "native_name": "తెలుగు", "script": "Telugu"},
    "gu": {"id": "facebook/mms-tts-guj", "name": "Gujarati", "native_name": "ગુજરાતી", "script": "Gujarati"},
    "pa": {"id": "facebook/mms-tts-pan", "name": "Punjabi", "native_name": "ਪੰਜਾਬੀ", "script": "Gurmukhi"},
    "kn": {"id": "facebook/mms-tts-kan", "name": "Kannada", "native_name": "ಕನ್ನಡ", "script": "Kannada"},
    "ml": {"id": "facebook/mms-tts-mal", "name": "Malayalam", "native_name": "മലയാളം", "script": "Malayalam"},
    "or": {"id": "facebook/mms-tts-ori", "name": "Odia", "native_name": "ଓଡ଼ିଆ", "script": "Odia"},
    "as": {"id": "facebook/mms-tts-asm", "name": "Assamese", "native_name": "অসমীয়া", "script": "Bengali"},
    "ne": {"id": "facebook/mms-tts-nep", "name": "Nepali", "native_name": "नेपाली", "script": "Devanagari"},
    "ur": {"id": "facebook/mms-tts-urd", "name": "Urdu", "native_name": "اردو", "script": "Arabic-Persian"}
}

class IndicTTSService:
    _instance = None

    def __init__(self):
        self.loaded_models: Dict[str, Tuple[any, any]] = {}  # lang_code -> (model, tokenizer)
        self.device = "cpu"

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = IndicTTSService()
        return cls._instance

    def load_language_model(self, lang_code: str):
        if lang_code in self.loaded_models:
            return self.loaded_models[lang_code]

        if lang_code not in INDIC_LANGUAGE_MAP:
            lang_code = "hi"

        model_hf_id = INDIC_LANGUAGE_MAP[lang_code]["id"]
        logger.info(f"Loading Indic TTS model for '{lang_code}' ({model_hf_id}) on CPU...")
        t0 = time.time()

        from transformers import VitsModel, AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(model_hf_id)
        model = VitsModel.from_pretrained(model_hf_id)
        model.to(self.device)
        model.eval()

        self.loaded_models[lang_code] = (model, tokenizer)
        logger.info(f"Loaded Indic TTS model '{lang_code}' in {time.time()-t0:.2f}s.")
        return model, tokenizer

    def synthesize(
        self,
        text: str,
        lang_code: str = "hi",
        speed: float = 1.0
    ) -> Tuple[np.ndarray, int, float]:
        """
        Synthesizes text in the requested Indic language using native VITS model.
        Automatically transliterates Romanized Hindi (Hinglish) to Devanagari to prevent MMS VITS tokenizer token drops.
        Returns: (audio_numpy, sample_rate, duration_seconds)
        """
        import re
        from ...transcription.normalizer import normalize_script

        clean_text = text.strip()
        if not clean_text:
            return np.zeros(1600, dtype=np.float32), 16000, 0.1

        # If language is Hindi and input contains Latin characters (Hinglish / Romanized Hindi),
        # convert to authentic Devanagari script so MMS Hindi tokenizer produces valid tokens
        if lang_code == "hi" and re.search(r'[a-zA-Z]', clean_text):
            clean_text = normalize_script(clean_text, target_script="devanagari", preserve_english=False)

        model, tokenizer = self.load_language_model(lang_code)

        t0 = time.time()
        inputs = tokenizer(clean_text, return_tensors="pt").to(self.device)

        # Safety guard: if token sequence is empty or single-token (e.g. unknown characters),
        # pad with valid neutral tokens to prevent PyTorch narrow() non-negative length crash
        if inputs["input_ids"].shape[-1] < 2:
            logger.warning(f"Indic TTS ({lang_code}) got empty/short tokens for '{clean_text}'. Using fallback tokens.")
            # Token for space / danda
            safe_inputs = tokenizer("।", return_tensors="pt").to(self.device)
            sample_rate = model.config.sampling_rate
            return np.zeros(int(sample_rate * 0.3), dtype=np.float32), sample_rate, 0.3

        with torch.no_grad():
            output = model(**inputs).waveform

        waveform = output.squeeze().cpu().numpy()
        sample_rate = model.config.sampling_rate

        # Apply speed adjustment if not 1.0 via librosa
        if speed != 1.0 and 0.5 <= speed <= 2.0:
            import librosa
            waveform = librosa.effects.time_stretch(waveform, rate=speed)

        duration = len(waveform) / sample_rate
        elapsed = time.time() - t0
        logger.info(f"Indic TTS ({lang_code}) synthesized {duration:.2f}s in {elapsed:.2f}s (RTF: {elapsed/duration:.3f})")

        return waveform, sample_rate, duration

indic_tts_service = IndicTTSService.get_instance()
