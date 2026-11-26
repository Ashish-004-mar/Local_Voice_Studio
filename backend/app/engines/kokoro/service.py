import os
import re
import time
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Callable
import numpy as np
import soundfile as sf
from ...core.config import MODELS_DIR

logger = logging.getLogger(__name__)

# Categorized Kokoro studio narrator voices
BUILTIN_VOICES = [
    # American Female
    {"id": "af_heart", "name": "Heart (Premium Narrator)", "gender": "female", "accent": "American", "category": "Narrator / Storytelling"},
    {"id": "af_bella", "name": "Bella (Warm & Expressive)", "gender": "female", "accent": "American", "category": "Warm / Conversational"},
    {"id": "af_sarah", "name": "Sarah (Professional Documentary)", "gender": "female", "accent": "American", "category": "Documentary / News"},
    {"id": "af_nicole", "name": "Nicole (Whisper / Intimate)", "gender": "female", "accent": "American", "category": "Calm / Intimate"},
    {"id": "af_sky", "name": "Sky (Dynamic & Engaging)", "gender": "female", "accent": "American", "category": "Commercial / Dynamic"},
    {"id": "af_alloy", "name": "Alloy (Clear & Neutral)", "gender": "female", "accent": "American", "category": "Neutral / Educational"},
    {"id": "af_aoede", "name": "Aoede (Cinematic Depth)", "gender": "female", "accent": "American", "category": "Cinematic / Drama"},
    {"id": "af_jessica", "name": "Jessica (Bright & Crisp)", "gender": "female", "accent": "American", "category": "Explainer / Tech"},
    {"id": "af_kore", "name": "Kore (Solemn & Reflective)", "gender": "female", "accent": "American", "category": "Historical / Serious"},
    {"id": "af_nova", "name": "Nova (Energetic & Fresh)", "gender": "female", "accent": "American", "category": "Youthful / Upbeat"},
    {"id": "af_river", "name": "River (Melodic Flow)", "gender": "female", "accent": "American", "category": "Audiobook / Story"},
    # American Male
    {"id": "am_adam", "name": "Adam (Deep Documentary)", "gender": "male", "accent": "American", "category": "Documentary / Deep"},
    {"id": "am_michael", "name": "Michael (Authoritative Voice)", "gender": "male", "accent": "American", "category": "News / Authority"},
    {"id": "am_echo", "name": "Echo (Cinematic Narrator)", "gender": "male", "accent": "American", "category": "Cinematic / Trailer"},
    {"id": "am_eric", "name": "Eric (Conversational Podcast)", "gender": "male", "accent": "American", "category": "Podcast / Natural"},
    {"id": "am_fenrir", "name": "Fenrir (Dark & Mysterious)", "gender": "male", "accent": "American", "category": "Mystery / True Crime"},
    {"id": "am_liam", "name": "Liam (Warm & Reassuring)", "gender": "male", "accent": "American", "category": "Warm / Educational"},
    {"id": "am_onyx", "name": "Onyx (Resonant Bass)", "gender": "male", "accent": "American", "category": "Deep Bass / Dramatic"},
    {"id": "am_puck", "name": "Puck (Playful & Expressive)", "gender": "male", "accent": "American", "category": "Engaging / Expressive"},
    {"id": "am_santa", "name": "Santa (Rich & Grand)", "gender": "male", "accent": "American", "category": "Grand / Storyteller"},
    # British Female
    {"id": "bf_emma", "name": "Emma (Prestigious BBC Style)", "gender": "female", "accent": "British", "category": "Documentary / BBC"},
    {"id": "bf_isabella", "name": "Isabella (Refined Elegance)", "gender": "female", "accent": "British", "category": "Historical / Refined"},
    {"id": "bf_alice", "name": "Alice (Articulate & Crisp)", "gender": "female", "accent": "British", "category": "Academic / Literary"},
    {"id": "bf_lily", "name": "Lily (Gentle Narrative)", "gender": "female", "accent": "British", "category": "Gentle / Audiobook"},
    # British Male
    {"id": "bm_george", "name": "George (Classic Documentary)", "gender": "male", "accent": "British", "category": "Nature / Historical Doc"},
    {"id": "bm_daniel", "name": "Daniel (Sophisticated & Calm)", "gender": "male", "accent": "British", "category": "Intellectual / Formal"},
    {"id": "bm_fable", "name": "Fable (Mythic Storyteller)", "gender": "male", "accent": "British", "category": "Folklore / Legend"},
    {"id": "bm_lewis", "name": "Lewis (Compelling & Sharp)", "gender": "male", "accent": "British", "category": "Drama / Narrative"},
]

class KokoroService:
    _instance = None

    def __init__(self):
        self.kokoro = None
        self.model_path = MODELS_DIR / "kokoro" / "kokoro-v1.0.onnx"
        self.voices_path = MODELS_DIR / "kokoro" / "voices-v1.0.bin"
        self.is_loaded = False

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = KokoroService()
        return cls._instance

    def load_model(self):
        if self.is_loaded and self.kokoro is not None:
            return
        
        if not self.model_path.exists() or not self.voices_path.exists():
            raise FileNotFoundError("Kokoro model files are missing from models/kokoro directory.")

        from kokoro_onnx import Kokoro
        logger.info(f"Loading Kokoro ONNX from {self.model_path}...")
        self.kokoro = Kokoro(str(self.model_path), str(self.voices_path))
        self.is_loaded = True
        logger.info("Kokoro ONNX loaded successfully.")

    def unload_model(self):
        self.kokoro = None
        self.is_loaded = False
        import gc
        gc.collect()
        logger.info("Kokoro model unloaded from memory.")

    def get_available_voices(self) -> List[Dict]:
        return BUILTIN_VOICES

    def apply_pronunciations(self, text: str, pronunciations: Dict[str, str]) -> str:
        """Substitutes user-defined pronunciations using whole-word regex."""
        if not pronunciations:
            return text
        for word, replacement in pronunciations.items():
            pattern = re.compile(rf'\b{re.escape(word)}\b', re.IGNORECASE)
            text = pattern.sub(replacement, text)
        return text

    def synthesize(
        self,
        text: str,
        voice: str = "af_heart",
        speed: float = 1.0,
        lang: str = "en-us",
        pronunciations: Optional[Dict[str, str]] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[np.ndarray, int, float]:
        """
        Synthesizes speech from text on CPU.
        Returns: (audio_numpy, sample_rate, duration_seconds)
        """
        if not self.is_loaded or self.kokoro is None:
            self.load_model()

        clean_text = text.strip()
        if not clean_text:
            # Return 0.2s of silence if empty
            sr = 24000
            return np.zeros(int(sr * 0.2), dtype=np.float32), sr, 0.2

        if pronunciations:
            clean_text = self.apply_pronunciations(clean_text, pronunciations)

        # Clamp speed safely between 0.5 and 2.0
        speed = max(0.5, min(2.0, float(speed)))

        t0 = time.time()

        if lang == "hi":
            samples, sample_rate = self._synthesize_hindi_smart(
                clean_text,
                voice=voice,
                speed=speed,
                progress_callback=progress_callback,
                cancel_check=cancel_check
            )
        else:
            if progress_callback:
                progress_callback(10, 100, "Synthesizing speech...")
            samples, sample_rate = self.kokoro.create(clean_text, voice=voice, speed=speed, lang=lang)
            if progress_callback:
                progress_callback(100, 100, "Completed")

        duration = len(samples) / sample_rate
        elapsed = time.time() - t0
        logger.info(f"Kokoro generated {duration:.2f}s of audio in {elapsed:.2f}s (RTF: {elapsed/max(duration, 0.01):.3f})")

        return samples, sample_rate, duration

    def _synthesize_hindi_smart(
        self,
        text: str,
        voice: str,
        speed: float = 1.0,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[np.ndarray, int]:
        """
        Handles Devanagari, Hinglish, and Code-Mixed Hindi+English cleanly via Kokoro phonemes:
        - Converts Romanized Hindi to Devanagari while preserving genuine English words.
        - Phonemizes Devanagari with 'hi' and English with 'en-us' separately so espeak never inserts 'en' artifacts.
        - Splits long paragraphs by sentence so Kokoro's phoneme limit is never exceeded.
        """
        from ...transcription.normalizer import normalize_script, is_hinglish_or_hindi_text

        if not is_hinglish_or_hindi_text(text):
            # Pure English text given to a Hindi narrator -> speak fluent English in that voice
            return self.kokoro.create(text, voice=voice, speed=speed, lang="en-us")

        mixed_text = normalize_script(text, target_script="mixed", preserve_english=True)
        # Fix espeak-ng Hindi pronunciation quirks & normalize Devanagari danda to period for clean pauses
        mixed_text = mixed_text.replace("मुंबई", "Mumbai").replace("मुम्बई", "Mumbai")
        mixed_text = re.sub(r'[।॥]+', '.', mixed_text)

        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', mixed_text) if s.strip()]
        if not sentences:
            sentences = [mixed_text]

        tok = self.kokoro.tokenizer
        sr = 24000
        pause_samples = int(sr * 0.22 / max(speed, 0.5))
        total_sents = len(sentences)

        # Phase 1: Phonemize each sentence with accurate Hindi vs English run separation
        sent_phonemes: List[str] = []
        for idx_s, sent in enumerate(sentences):
            if cancel_check and cancel_check():
                raise InterruptedError("Synthesis cancelled by user.")
            if progress_callback and idx_s % 10 == 0:
                progress_callback(
                    int((idx_s / max(total_sents, 1)) * 20),
                    100,
                    f"Preparing phonemes {idx_s + 1}/{total_sents}..."
                )
            # Split into Devanagari runs vs Latin/Numeric runs, keeping punctuation attached safely
            runs = re.findall(r'[\u0900-\u097F\s,;:—–\-"\'()]+|[a-zA-Z0-9\s.,!?;:\-\'"()]+', sent)
            ph_parts = []
            for run in runs:
                if not run.strip():
                    continue
                has_deva = bool(re.search(r'[\u0900-\u097F]', run))
                has_latin = bool(re.search(r'[a-zA-Z0-9]', run))
                if has_deva and not has_latin:
                    ph = tok.phonemize(run, lang="hi", norm=False)
                elif has_latin and not has_deva:
                    ph = tok.phonemize(run, lang="en-us", norm=True)
                else:
                    ph = tok.phonemize(run, lang="hi", norm=False)
                ph = re.sub(r'\([a-z-]+\)', '', ph).strip()
                if ph:
                    ph_parts.append(ph)

            combined_ph = " ".join(ph_parts).strip()
            if not combined_ph:
                continue

            if len(combined_ph) > 420:
                sub_chunks = [c.strip() for c in re.split(r'(?<=[,;:])\s+', combined_ph) if c.strip()]
                sent_phonemes.extend(sub_chunks)
            else:
                sent_phonemes.append(combined_ph)

        # Phase 2: Pack consecutive short phoneme sentences up to 400 chars so long scripts need ~4x fewer ONNX calls
        packed_batches: List[str] = []
        buf = ""
        for ph_s in sent_phonemes:
            if not ph_s:
                continue
            cand = f"{buf} {ph_s}".strip() if buf else ph_s
            if len(cand) <= 400:
                buf = cand
            else:
                if buf:
                    packed_batches.append(buf)
                buf = ph_s
        if buf:
            packed_batches.append(buf)

        # Phase 3: Synthesize packed phoneme batches with progress & cancellation checks
        all_audio = []
        total_batches = len(packed_batches)
        for idx_b, chunk_ph in enumerate(packed_batches):
            if cancel_check and cancel_check():
                raise InterruptedError("Synthesis cancelled by user.")
            if progress_callback:
                pct = 20 + int((idx_b / max(total_batches, 1)) * 78)
                progress_callback(
                    pct,
                    100,
                    f"Synthesizing Hindi narration batch {idx_b + 1}/{total_batches}..."
                )
            audio_chunk, sr = self.kokoro.create(chunk_ph, voice=voice, speed=speed, is_phonemes=True)
            all_audio.append(audio_chunk)
            if idx_b < total_batches - 1:
                all_audio.append(np.zeros(pause_samples, dtype=np.float32))

        if not all_audio:
            return np.zeros(int(sr * 0.3), dtype=np.float32), sr

        full_audio = np.concatenate(all_audio).astype(np.float32)
        return full_audio, sr

kokoro_service = KokoroService.get_instance()
