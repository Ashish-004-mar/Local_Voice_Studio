import gc
import logging
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
import torch

from ...core.config import MODELS_DIR

logger = logging.getLogger(__name__)


class IndicF5Service:
    """
    100% offline CPU-compatible AI4Bharat IndicF5 zero-shot voice cloning engine.
    Trained natively on 1,417 hours of Indian speech (Hindi, Indian English,
    Bengali, Marathi, Tamil, Telugu, Gujarati, Punjabi, Kannada, Malayalam, Odia, Assamese).
    Produces natural, human-like Indian voice cloning without OpenVoice conversion artifacts.
    """

    _instance = None

    def __init__(self):
        self.model_dir = MODELS_DIR / "indicf5"
        self.safetensors_path = self.model_dir / "model.safetensors"
        self.vocab_path = self.model_dir / "checkpoints" / "vocab.txt"
        self.vocos_dir = MODELS_DIR / "vocos"
        self.ema_model = None
        self.vocoder = None
        self.is_loaded = False
        self._ref_transcript_cache: Dict[str, str] = {}

    @classmethod
    def get_instance(cls) -> "IndicF5Service":
        if cls._instance is None:
            cls._instance = IndicF5Service()
        return cls._instance

    def is_available(self) -> bool:
        return (
            self.safetensors_path.exists()
            and self.safetensors_path.stat().st_size > 1_000_000_000
            and self.vocab_path.exists()
            and (self.vocos_dir / "config.yaml").exists()
            and (self.vocos_dir / "pytorch_model.bin").exists()
        )

    def _ensure_import_path(self):
        model_dir_str = str(self.model_dir)
        if model_dir_str not in sys.path:
            sys.path.insert(0, model_dir_str)
        # f5_tts.model.__init__ imports Trainer (wandb/accelerate); stub it for inference-only offline use
        if "f5_tts.model.trainer" not in sys.modules:
            import types
            trainer_stub = types.ModuleType("f5_tts.model.trainer")
            trainer_stub.Trainer = object
            sys.modules["f5_tts.model.trainer"] = trainer_stub

    def _free_memory_if_needed(self):
        try:
            import psutil
            mem = psutil.virtual_memory()
            if mem.percent > 72.0:
                logger.info(f"RAM at {mem.percent:.1f}% — unloading heavy idle engines before loading IndicF5.")
                try:
                    from ..xtts.service import xtts_service
                    if xtts_service.is_loaded:
                        xtts_service.unload_model()
                except Exception:
                    pass
                try:
                    from ..openvoice.service import openvoice_service
                    if openvoice_service.is_loaded:
                        openvoice_service.unload_model()
                except Exception:
                    pass
                gc.collect()
        except Exception:
            pass

    def load_model(self):
        if self.is_loaded and self.ema_model is not None and self.vocoder is not None:
            return
        if not self.is_available():
            raise FileNotFoundError(
                f"IndicF5 weights or local Vocos files missing in {self.model_dir} / {self.vocos_dir}"
            )

        self._free_memory_if_needed()
        self._ensure_import_path()
        t0 = time.time()
        logger.info(f"Loading IndicF5 offline model from {self.safetensors_path}...")

        from safetensors.torch import load_file
        from f5_tts.infer.utils_infer import load_vocoder
        from f5_tts.model import CFM, DiT
        from f5_tts.model.utils import get_tokenizer

        # 1. Load local Vocos vocoder (zero internet calls)
        self.vocoder = load_vocoder(
            vocoder_name="vocos",
            is_local=True,
            local_path=str(self.vocos_dir),
            device="cpu",
        )

        # 2. Build DiT + CFM architecture matching IndicF5
        vocab_char_map, vocab_size = get_tokenizer(str(self.vocab_path), "custom")
        model_cfg = dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)
        self.ema_model = CFM(
            transformer=DiT(**model_cfg, text_num_embeds=vocab_size, mel_dim=100),
            mel_spec_kwargs=dict(
                n_fft=1024,
                hop_length=256,
                win_length=1024,
                n_mel_channels=100,
                target_sample_rate=24000,
                mel_spec_type="vocos",
            ),
            odeint_kwargs=dict(method="euler"),
            vocab_char_map=vocab_char_map,
        ).to("cpu")

        # 3. Load safetensors weights cleanly (strip _orig_mod. prefix if compiled during training)
        state_dict = load_file(str(self.safetensors_path), device="cpu")
        ema_state_dict = {}
        vocoder_state_dict = {}
        for key, value in state_dict.items():
            if key.startswith("ema_model._orig_mod."):
                ema_state_dict[key[len("ema_model._orig_mod."):]] = value
            elif key.startswith("ema_model."):
                ema_state_dict[key[len("ema_model."):]] = value
            elif key.startswith("vocoder._orig_mod."):
                vocoder_state_dict[key[len("vocoder._orig_mod."):]] = value
            elif key.startswith("vocoder."):
                vocoder_state_dict[key[len("vocoder."):]] = value

        missing, unexpected = self.ema_model.load_state_dict(ema_state_dict, strict=False)
        if vocoder_state_dict:
            self.vocoder.load_state_dict(vocoder_state_dict, strict=False)

        self.ema_model.eval()
        self.vocoder.eval()
        try:
            torch.set_num_threads(min(6, os.cpu_count() or 4))
        except Exception:
            pass
        self.is_loaded = True
        logger.info(
            f"IndicF5 loaded in {time.time() - t0:.2f}s (missing={len(missing)}, unexpected={len(unexpected)})."
        )

    def unload_model(self):
        self.ema_model = None
        self.vocoder = None
        self.is_loaded = False
        gc.collect()
        logger.info("IndicF5 unloaded from memory.")

    def _prepare_reference_clip_and_text(
        self,
        ref_audio_path: str,
        ref_text: Optional[str] = None,
        language: str = "hi",
    ) -> Tuple[str, str, bool]:
        """
        Extracts a clean 4.5-5.5s speech clip from ref_audio_path and ensures an accurate
        matching transcript (using IndicConformer Hindi ONNX or Whisper).
        Caches inside the voice profile directory so repeat generations take 0s.
        Returns: (clip_path, prepared_ref_text, should_unlink)
        """
        from pydub import AudioSegment, silence
        from ...transcription.normalizer import normalize_script, is_hinglish_or_hindi_text

        src_path = Path(str(ref_audio_path))
        profile_cache_clip = src_path.parent / f"indicf5_ref_clip_{language}.wav"
        profile_cache_txt = src_path.parent / f"indicf5_ref_txt_{language}.txt"

        if (
            "voice_profiles" in str(src_path)
            and profile_cache_clip.exists()
            and profile_cache_txt.exists()
        ):
            cached_txt = profile_cache_txt.read_text(encoding="utf-8").strip()
            if cached_txt:
                return str(profile_cache_clip), cached_txt, False

        aseg = AudioSegment.from_file(str(src_path)).set_channels(1)

        # Keep reference clip between 4.5s and 5.5s for fast CPU attention & clean alignment
        temp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
        temp_wav.close()
        clipped = False

        if len(aseg) > 5800:
            clipped = True
            segs = silence.split_on_silence(
                aseg, min_silence_len=600, silence_thresh=-45, keep_silence=200, seek_step=10
            )
            acc = AudioSegment.silent(duration=0)
            for seg in segs:
                if len(acc) >= 4000 and len(acc) + len(seg) > 5500:
                    break
                if len(acc) + len(seg) <= 5800:
                    acc += seg
                elif len(acc) == 0:
                    acc = seg[:5300]
                    break
            aseg = acc if len(acc) >= 2500 else aseg[:5300]

        lead = silence.detect_leading_silence(aseg, silence_threshold=-45)
        aseg = aseg[lead:] + AudioSegment.silent(duration=50)
        aseg.export(temp_wav.name, format="wav")

        # Transcribe the exact clip using IndicConformer Hindi (3s) or Whisper
        clean_ref_text = (ref_text or "").strip()
        if clipped or not clean_ref_text:
            cache_key = f"{src_path}:{len(aseg)}:{language}"
            if cache_key in self._ref_transcript_cache:
                clean_ref_text = self._ref_transcript_cache[cache_key]
            else:
                try:
                    if language == "hi":
                        from ..indicconformer.service import indicconformer_service
                        if indicconformer_service.is_available():
                            res = indicconformer_service.transcribe(temp_wav.name, language="hi", script_type="devanagari")
                            clean_ref_text = (res.get("text") or "").strip()
                    if not clean_ref_text:
                        from ..whisper.service import whisper_service
                        res = whisper_service.transcribe(
                            temp_wav.name,
                            language=language if language != "auto" else "hi",
                            script_type="devanagari" if language == "hi" else "romanized",
                        )
                        clean_ref_text = (res.get("text") or "").strip()
                    if clean_ref_text:
                        self._ref_transcript_cache[cache_key] = clean_ref_text
                except Exception as e:
                    logger.warning(f"Local ref clip transcription failed: {e}")

        if not clean_ref_text:
            clean_ref_text = "नमस्ते, यह मेरी आवाज़ का सैंपल है।"

        if language == "hi" or is_hinglish_or_hindi_text(clean_ref_text):
            clean_ref_text = normalize_script(clean_ref_text, target_script="devanagari", preserve_english=False)

        clean_ref_text = re.sub(r'[।॥]+', '.', clean_ref_text).strip()
        if not clean_ref_text.endswith((".", "!", "?")):
            clean_ref_text += "."
        clean_ref_text += " "

        # Persist cache in voice profile folder so repeat generations are instant
        if "voice_profiles" in str(src_path):
            try:
                import shutil
                shutil.copy2(temp_wav.name, profile_cache_clip)
                profile_cache_txt.write_text(clean_ref_text, encoding="utf-8")
            except Exception:
                pass

        return temp_wav.name, clean_ref_text, True

    @staticmethod
    def _safe_chunk_text(text: str, max_chars: int = 95) -> List[str]:
        """
        Splits text cleanly on sentence/clause boundaries AND word boundaries so that
        no chunk exceeds `max_chars` Unicode characters — even when ASR transcripts
        or user scripts lack punctuation. Prevents IndicF5 DiT duration collapse (buzz/beep).
        """
        clean = re.sub(r"\s+", " ", (text or "").strip())
        if not clean:
            return []

        # Split on sentence-ending punctuation first
        raw_parts = re.split(r"(?<=[।॥.!?])\s+|\n+", clean)
        chunks: List[str] = []

        for part in raw_parts:
            part = part.strip()
            if not part:
                continue
            if len(part) <= max_chars:
                chunks.append(part)
                continue

            # Split oversized unpunctuated segment on clause punctuation or word boundaries
            sub_parts = re.split(r"(?<=[,;—–:])\s+", part)
            for sub in sub_parts:
                sub = sub.strip()
                if not sub:
                    continue
                if len(sub) <= max_chars:
                    chunks.append(sub)
                    continue

                words = sub.split(" ")
                cur = ""
                for w in words:
                    if not w:
                        continue
                    candidate = f"{cur} {w}".strip() if cur else w
                    if len(candidate) <= max_chars:
                        cur = candidate
                    else:
                        if cur:
                            chunks.append(cur)
                        # If a single word somehow exceeds max_chars, slice it safely
                        if len(w) > max_chars:
                            for i in range(0, len(w), max_chars):
                                chunks.append(w[i : i + max_chars])
                            cur = ""
                        else:
                            cur = w
                if cur:
                    chunks.append(cur)

        # Merge tiny trailing fragments (< 12 chars) into previous chunk if room allows
        merged: List[str] = []
        for c in chunks:
            if merged and len(c) < 12 and len(merged[-1]) + 1 + len(c) <= max_chars + 20:
                merged[-1] = f"{merged[-1]} {c}"
            else:
                merged.append(c)
        return merged or [clean[:max_chars]]

    def synthesize(
        self,
        text: str,
        speaker_wav: str,
        ref_text: Optional[str] = None,
        language: str = "hi",
        speed: float = 1.0,
        nfe_step: int = 16,
        cfg_strength: float = 2.0,
        output_wav_path: Optional[str] = None,
        apply_mastering: bool = True,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Tuple[np.ndarray, int, float]:
        if not self.is_loaded or self.ema_model is None:
            self.load_model()

        self._ensure_import_path()
        from f5_tts.infer.utils_infer import chunk_text, infer_batch_process
        from ...transcription.normalizer import (
            expand_hindi_numbers_and_acronyms,
            is_hinglish_or_hindi_text,
            normalize_script,
        )

        clean_text = (text or "").strip()
        if not clean_text:
            sr = 24000
            return np.zeros(int(sr * 0.2), dtype=np.float32), sr, 0.2

        if progress_callback:
            progress_callback(5, 100, "Aligning reference voice clip...")

        ref_clip_path, prepared_ref_text, should_unlink = self._prepare_reference_clip_and_text(
            speaker_wav, ref_text=ref_text, language=language
        )

        try:
            # Normalize target text for crisp Indian pronunciation (zero totla pan)
            if language == "hi" or is_hinglish_or_hindi_text(clean_text):
                synth_text = normalize_script(clean_text, target_script="devanagari", preserve_english=False)
                synth_text = expand_hindi_numbers_and_acronyms(synth_text)
                synth_text = re.sub(r'[।॥]+', '.', synth_text)
            else:
                synth_text = clean_text

            ref_np, ref_sr = sf.read(ref_clip_path, dtype="float32")
            if ref_np.ndim > 1:
                ref_np = np.mean(ref_np, axis=1)
            ref_audio_t = torch.from_numpy(ref_np).unsqueeze(0)
            ref_dur = ref_audio_t.shape[-1] / float(ref_sr)
            # Use safe Unicode character + word-boundary chunking (~70-105 chars per chunk)
            # so unpunctuated transcripts never trigger IndicF5 DiT duration collapse.
            safe_max_chars = max(70, min(105, int(len(prepared_ref_text) / max(ref_dur, 2.0) * 6.5)))
            batches: List[str] = self._safe_chunk_text(synth_text, max_chars=safe_max_chars)
            if not batches:
                batches = [synth_text]

            total_batches = len(batches)
            speed = max(0.6, min(1.8, float(speed)))
            all_waves: List[np.ndarray] = []
            sr = 24000
            pause_arr = np.zeros(int(sr * 0.14 / max(speed, 0.6)), dtype=np.float32)

            t0 = time.time()
            with torch.inference_mode():
                for idx, batch_text in enumerate(batches):
                    if cancel_check and cancel_check():
                        raise InterruptedError("Synthesis cancelled by user.")
                    if progress_callback:
                        pct = 10 + int((idx / max(total_batches, 1)) * 85)
                        progress_callback(pct, 100, f"IndicF5 cloning chunk {idx + 1}/{total_batches}...")

                    wave, out_sr, _ = infer_batch_process(
                        (ref_audio_t, ref_sr),
                        prepared_ref_text,
                        [batch_text],
                        self.ema_model,
                        self.vocoder,
                        mel_spec_type="vocos",
                        nfe_step=nfe_step,
                        cfg_strength=cfg_strength,
                        sway_sampling_coef=-1.0,
                        speed=speed,
                        device="cpu",
                    )
                    sr = out_sr
                    all_waves.append(np.asarray(wave, dtype=np.float32))
                    if idx < total_batches - 1:
                        all_waves.append(pause_arr)

            final_audio = np.concatenate(all_waves) if all_waves else np.zeros(int(sr * 0.2), dtype=np.float32)
            if apply_mastering:
                from ..xtts.service import master_output_audio
                from ...audio.enhancer import speech_enhancer
                final_audio = master_output_audio(final_audio, sr)
                final_audio = speech_enhancer.normalize_lufs(final_audio, sr, target_lufs=-16.0, ceiling_db=-1.0)

            duration = len(final_audio) / float(sr)
            elapsed = time.time() - t0
            logger.info(
                f"IndicF5 generated {duration:.2f}s cloned audio in {elapsed:.2f}s "
                f"(RTF: {elapsed / max(duration, 0.01):.2f}, nfe_step={nfe_step})"
            )

            if output_wav_path:
                Path(output_wav_path).parent.mkdir(parents=True, exist_ok=True)
                sf.write(str(output_wav_path), final_audio, sr)

            if progress_callback:
                progress_callback(100, 100, "Completed")

            return final_audio, sr, duration
        finally:
            try:
                if should_unlink and os.path.exists(ref_clip_path):
                    os.unlink(ref_clip_path)
            except Exception:
                pass


indicf5_service = IndicF5Service.get_instance()
