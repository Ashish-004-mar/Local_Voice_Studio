"""
High-Fidelity Multilingual Voice Cloning Engine powered by Coqui XTTS-v2,
NoiseReduce spectral denoising, and Spotify Pedalboard studio mastering.
Runs 100% offline on CPU once weights are present in models/xtts_v2.
"""

import os
import re
import time
import logging
from pathlib import Path
from typing import Tuple, Optional, Union, List, Callable
import numpy as np
import soundfile as sf
import torch

os.environ.setdefault("COQUI_TOS_AGREED", "1")

from ...core.config import MODELS_DIR

logger = logging.getLogger(__name__)


def enhance_reference_audio(input_path: Union[str, Path], output_path: Union[str, Path]) -> str:
    """
    Gently cleans reference audio while preserving full vocal fundamentals (baritone bass & formants)
    for authentic speaker timbre cloning without over-compression or gating artifacts.
    """
    import librosa
    import noisereduce as nr
    import scipy.signal

    input_path = str(input_path)
    output_path = str(output_path)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    y, sr = librosa.load(input_path, sr=22050, mono=True)
    y_trim, _ = librosa.effects.trim(y, top_db=30)
    if len(y_trim) < int(sr * 1.0):
        y_trim = y

    # Sub-45Hz rumble removal only — preserves full vocal chest fundamentals (>= 60Hz)
    b, a = scipy.signal.butter(2, 45.0 / (sr / 2.0), btype="high")
    y_clean = scipy.signal.filtfilt(b, a, y_trim).astype(np.float32)

    # Apply light stationary denoise only if measurable background hiss is present
    frame_rms = librosa.feature.rms(y=y_clean, frame_length=int(sr * 0.03), hop_length=int(sr * 0.01))[0]
    noise_floor = float(np.percentile(frame_rms, 10)) if len(frame_rms) > 0 else 0.0
    if noise_floor > 0.006:
        y_clean = nr.reduce_noise(y=y_clean, sr=sr, prop_decrease=0.40, stationary=True)

    peak = float(np.max(np.abs(y_clean))) if len(y_clean) > 0 else 1.0
    if peak > 1e-4:
        y_clean = (y_clean / peak) * 0.86

    sf.write(output_path, y_clean.astype(np.float32), sr, subtype="PCM_16")
    return output_path


def master_output_audio(samples: np.ndarray, sr: int) -> np.ndarray:
    """
    Applies broadcast-grade studio mastering via Spotify Pedalboard:
    - 50Hz Highpass to eliminate DC/subsonic rumble without thinning male baritone warmth
    - Subtle +1.2dB presence boost at 3.0kHz for crisp vocal clarity
    - Gentle broadcast compression & -1.0 dBFS limiter
    """
    from pedalboard import Pedalboard, HighpassFilter, PeakFilter, Compressor, Limiter

    if len(samples) == 0:
        return samples

    board = Pedalboard([
        HighpassFilter(cutoff_frequency_hz=50.0),
        PeakFilter(cutoff_frequency_hz=3000.0, gain_db=1.2, q=0.8),
        Compressor(threshold_db=-18.0, ratio=2.0, attack_ms=8.0, release_ms=120.0),
        Limiter(threshold_db=-1.0),
    ])
    mastered = board(samples.astype(np.float32), sr)
    peak = float(np.max(np.abs(mastered)))
    if peak > 1e-4:
        mastered = (mastered / peak) * 0.89
    return mastered.astype(np.float32)


class XTTSService:
    _instance = None

    def __init__(self):
        self.model = None
        self.config = None
        self.model_dir = MODELS_DIR / "xtts_v2"
        self.is_loaded = False
        self.device = "cpu"

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = XTTSService()
        return cls._instance

    def is_available(self) -> bool:
        """Checks whether local XTTS-v2 weights are completely present on disk."""
        ckpt = self.model_dir / "model.pth"
        cfg = self.model_dir / "config.json"
        vocab = self.model_dir / "vocab.json"
        return (
            cfg.exists()
            and vocab.exists()
            and ckpt.exists()
            and ckpt.stat().st_size > 1_500_000_000  # ~1.8GB full checkpoint
        )

    def load_model(self):
        if self.is_loaded and self.model is not None:
            return

        if not self.is_available():
            raise FileNotFoundError(
                f"XTTS-v2 model files not found or incomplete in {self.model_dir}"
            )

        logger.info(f"Loading XTTS-v2 offline from {self.model_dir} on CPU...")
        t0 = time.time()

        from TTS.tts.configs.xtts_config import XttsConfig
        from TTS.tts.models import xtts as xtts_module
        from TTS.tts.models.xtts import Xtts
        from TTS.tts.layers.xtts.gpt_inference import GPT2InferenceModel
        import librosa

        # Compatibility patch 1: use librosa/soundfile instead of torchcodec for Windows CPU
        def _soundfile_load_audio(audiopath, sampling_rate):
            y, _ = librosa.load(str(audiopath), sr=sampling_rate, mono=True)
            audio = torch.from_numpy(y).float().unsqueeze(0)
            audio.clip_(-1, 1)
            return audio

        xtts_module.load_audio = _soundfile_load_audio

        # Compatibility patch 2: bridge transformers >= 5.x 'cache' kwarg to XTTS GPT2InferenceModel 'past_key_values'
        if not getattr(GPT2InferenceModel.forward, "_xtts_cache_patched", False):
            _orig_gpt_inf_forward = GPT2InferenceModel.forward

            def _patched_gpt_inf_forward(self_inf, input_ids=None, past_key_values=None, *args, **kwargs):
                if past_key_values is None and "cache" in kwargs:
                    past_key_values = kwargs.pop("cache")
                out = _orig_gpt_inf_forward(self_inf, input_ids=input_ids, past_key_values=past_key_values, *args, **kwargs)
                if isinstance(out, dict) and "cache" not in out and out.get("past_key_values") is not None:
                    out["cache"] = out["past_key_values"]
                return out

            _patched_gpt_inf_forward._xtts_cache_patched = True
            GPT2InferenceModel.forward = _patched_gpt_inf_forward

        # Compatibility patch 3: num2words does not implement lang='hi', which causes NotImplementedError
        from TTS.tts.layers.xtts import tokenizer as xtts_tokenizer
        if not getattr(xtts_tokenizer, "_hi_num2words_patched", False):
            from ...transcription.normalizer import number_to_hindi_words
            _orig_expand_num = xtts_tokenizer._expand_number
            _orig_expand_ord = xtts_tokenizer._expand_ordinal
            _orig_expand_dec = xtts_tokenizer._expand_decimal_point
            _orig_expand_cur = xtts_tokenizer._expand_currency

            def _safe_expand_number(m, lang="en"):
                if str(lang).startswith("hi"):
                    return number_to_hindi_words(m.group(0))
                return _orig_expand_num(m, lang=lang)

            def _safe_expand_ordinal(m, lang="en"):
                if str(lang).startswith("hi"):
                    return number_to_hindi_words(m.group(1))
                return _orig_expand_ord(m, lang=lang)

            def _safe_expand_dec(m, lang="en"):
                if str(lang).startswith("hi"):
                    return number_to_hindi_words(m.group(1).replace(",", "."))
                return _orig_expand_dec(m, lang=lang)

            def _safe_expand_cur(m, lang="en", currency="USD"):
                if str(lang).startswith("hi"):
                    cleaned = re.sub(r"[^\d.]", "", m.group(0).replace(",", "."))
                    unit = {"USD": "डॉलर", "GBP": "पाउंड", "EUR": "यूरो"}.get(currency, "")
                    return f"{number_to_hindi_words(cleaned)} {unit}".strip()
                return _orig_expand_cur(m, lang=lang, currency=currency)

            xtts_tokenizer._expand_number = _safe_expand_number
            xtts_tokenizer._expand_ordinal = _safe_expand_ordinal
            xtts_tokenizer._expand_decimal_point = _safe_expand_dec
            xtts_tokenizer._expand_currency = _safe_expand_cur
            xtts_tokenizer._hi_num2words_patched = True

        config = XttsConfig()
        config.load_json(str(self.model_dir / "config.json"))
        model = Xtts.init_from_config(config)
        model.load_checkpoint(
            config,
            checkpoint_dir=str(self.model_dir),
            vocab_path=str(self.model_dir / "vocab.json"),
            eval=True,
            use_deepspeed=False,
        )
        model.to(self.device)
        model.eval()

        self.config = config
        self.model = model
        self.is_loaded = True
        logger.info(f"XTTS-v2 loaded offline in {time.time() - t0:.2f}s.")

    def unload_model(self):
        self.model = None
        self.config = None
        self.is_loaded = False
        import gc
        gc.collect()
        logger.info("XTTS-v2 unloaded from memory.")

    def extract_speaker_latents(
        self,
        reference_audio_paths: Union[str, Path, List[Union[str, Path]]],
        save_path: Optional[Union[str, Path]] = None,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Extracts XTTS-v2 speaker conditioning latents (gpt_cond_latent, speaker_embedding)
        from clean uncompressed reference speech slice(s). Using multiple clean diverse slices
        significantly boosts speaker identity consistency.
        """
        if not self.is_loaded or self.model is None:
            self.load_model()

        if isinstance(reference_audio_paths, (str, Path)):
            ref_list = [str(reference_audio_paths)]
        else:
            ref_list = [str(p) for p in reference_audio_paths if p and Path(p).exists()]

        if not ref_list:
            raise ValueError("No valid reference audio files provided for XTTS latent extraction.")

        is_multi = len(ref_list) > 1
        t0 = time.time()
        with torch.no_grad():
            gpt_cond_latent, speaker_embedding = self.model.get_conditioning_latents(
                audio_path=ref_list,
                gpt_cond_len=36 if is_multi else 30,
                gpt_cond_chunk_len=4,
                max_ref_length=12 if is_multi else 30,
                sound_norm_refs=False,
            )
        logger.info(f"XTTS-v2 latents extracted from {len(ref_list)} slice(s) in {time.time() - t0:.2f}s.")

        if save_path:
            save_path = Path(save_path)
            save_path.parent.mkdir(parents=True, exist_ok=True)
            torch.save(
                {
                    "gpt_cond_latent": gpt_cond_latent.cpu(),
                    "speaker_embedding": speaker_embedding.cpu(),
                    "version": 2,
                },
                str(save_path),
            )
            logger.info(f"Saved XTTS-v2 latents to {save_path}")

        return gpt_cond_latent, speaker_embedding

    @staticmethod
    def _build_inference_chunks(text: str, lang_code: str) -> List[str]:
        """
        Normalizes punctuation and groups/splits sentences into optimal chunks well inside
        XTTS-v2 character bounds (130 chars for Hindi, 200 chars for English) so very short
        lines are batched (reducing CPU per-call overhead) and long lines never truncate.
        """
        max_chars = 130 if lang_code == "hi" else 200
        text = re.sub(r'[।॥]+', '.', text)
        text = re.sub(r'\.{2,}', '.', text)
        text = re.sub(r'\s+', ' ', text).strip()
        if not text:
            return []

        raw_sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if s.strip()]
        normalized_pieces: List[str] = []

        for sent in raw_sentences:
            if len(sent) <= max_chars:
                normalized_pieces.append(sent)
                continue
            # Split overly long sentences at commas, semicolons, colons, or dashes
            sub_clauses = [c.strip() for c in re.split(r'(?<=[,;:\u2014\u2013-])\s+', sent) if c.strip()]
            for clause in sub_clauses:
                if len(clause) <= max_chars:
                    normalized_pieces.append(clause)
                else:
                    # Hard word-wrap if single clause exceeds max_chars
                    words = clause.split()
                    cur = ""
                    for w in words:
                        cand = f"{cur} {w}".strip() if cur else w
                        if len(cand) > max_chars and cur:
                            normalized_pieces.append(cur)
                            cur = w
                        else:
                            cur = cand
                    if cur:
                        normalized_pieces.append(cur)

        # Pack consecutive short pieces cleanly up to max_chars to cut CPU transformer call count
        packed: List[str] = []
        buf = ""
        for piece in normalized_pieces:
            cand = f"{buf} {piece}".strip() if buf else piece
            if len(cand) <= max_chars:
                buf = cand
            else:
                if buf:
                    packed.append(buf)
                buf = piece
        if buf:
            packed.append(buf)
        return packed

    def synthesize(
        self,
        text: str,
        language: str = "hi",
        speaker_wav: Optional[Union[str, Path, List[Union[str, Path]]]] = None,
        latents_path: Optional[Union[str, Path]] = None,
        speed: float = 1.0,
        temperature: float = 0.52,
        output_wav_path: Optional[Union[str, Path]] = None,
        apply_mastering: bool = True,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Tuple[np.ndarray, int, float]:
        """
        Synthesizes natural cloned voice speech directly in target language ('hi', 'en', etc.)
        using cached multi-slice XTTS-v2 speaker latents or reference wav(s).
        """
        if not self.is_loaded or self.model is None:
            self.load_model()

        clean_text = text.strip()
        sr = 24000
        if not clean_text:
            return np.zeros(int(sr * 0.2), dtype=np.float32), sr, 0.2

        # Normalize XTTS language code ('hi', 'en')
        lang_code = "hi" if language.startswith("hi") else ("en" if language.startswith("en") else language[:2].lower())
        if lang_code not in ("en", "es", "fr", "de", "it", "pt", "pl", "tr", "ru", "nl", "cs", "ar", "zh-cn", "hu", "ko", "ja", "hi"):
            lang_code = "en"

        # Expand digits/acronyms in Hindi BEFORE tokenization so XTTS num2words(hi) never fails
        if lang_code == "hi":
            from ...transcription.normalizer import expand_hindi_numbers_and_acronyms
            clean_text = expand_hindi_numbers_and_acronyms(clean_text)

        # Load cached latents if available, else compute & optionally cache
        if latents_path and Path(latents_path).exists():
            data = torch.load(str(latents_path), map_location=self.device)
            gpt_cond_latent = data["gpt_cond_latent"].to(self.device)
            speaker_embedding = data["speaker_embedding"].to(self.device)
        elif speaker_wav:
            gpt_cond_latent, speaker_embedding = self.extract_speaker_latents(
                speaker_wav, save_path=latents_path
            )
        else:
            raise ValueError("Either valid latents_path or speaker_wav is required for XTTS-v2 cloning.")

        chunks = self._build_inference_chunks(clean_text, lang_code)
        if not chunks:
            chunks = [clean_text]

        t0 = time.time()
        audio_chunks = []
        speed = max(0.6, min(1.8, float(speed)))
        pause_samples = int(sr * 0.16 / speed)
        total_chunks = len(chunks)

        with torch.no_grad():
            for idx, sent in enumerate(chunks):
                if cancel_check and cancel_check():
                    raise InterruptedError("Synthesis cancelled by user.")
                if not sent:
                    continue

                if progress_callback:
                    elapsed_so_far = time.time() - t0
                    eta_str = ""
                    if idx > 0:
                        avg_per_chunk = elapsed_so_far / idx
                        rem_sec = int(avg_per_chunk * (total_chunks - idx))
                        if rem_sec >= 60:
                            eta_str = f" (~{rem_sec // 60}m {rem_sec % 60}s left)"
                        else:
                            eta_str = f" (~{rem_sec}s left)"
                    progress_callback(
                        idx,
                        total_chunks,
                        f"Synthesizing cloned speech chunk {idx + 1}/{total_chunks}{eta_str}..."
                    )

                out = self.model.inference(
                    text=sent,
                    language=lang_code,
                    gpt_cond_latent=gpt_cond_latent,
                    speaker_embedding=speaker_embedding,
                    temperature=temperature,
                    length_penalty=1.0,
                    repetition_penalty=7.5,
                    top_k=40,
                    top_p=0.80,
                    speed=speed,
                    enable_text_splitting=False,
                )
                wav_np = np.array(out["wav"], dtype=np.float32).squeeze()
                if len(wav_np) > 0:
                    audio_chunks.append(wav_np)
                    if idx < total_chunks - 1:
                        audio_chunks.append(np.zeros(pause_samples, dtype=np.float32))

        if not audio_chunks:
            return np.zeros(int(sr * 0.3), dtype=np.float32), sr, 0.3

        full_wav = np.concatenate(audio_chunks).astype(np.float32)
        if apply_mastering:
            full_wav = master_output_audio(full_wav, sr)

        duration = len(full_wav) / sr
        elapsed = time.time() - t0
        logger.info(
            f"XTTS-v2 ({lang_code}) synthesized {duration:.2f}s across {total_chunks} chunk(s) in {elapsed:.2f}s (RTF: {elapsed / max(duration, 0.01):.2f})"
        )

        if output_wav_path:
            out_p = Path(output_wav_path)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(out_p), full_wav, sr)

        return full_wav, sr, duration


xtts_service = XTTSService.get_instance()
