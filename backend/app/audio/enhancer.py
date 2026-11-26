import logging
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import librosa
import numpy as np
import pyloudnorm as pyln
import soundfile as sf

from ..core.config import MODELS_DIR
from .audio_utils import ensure_wav_path

logger = logging.getLogger(__name__)

DEEPFILTER_EXE = MODELS_DIR / "deepfilternet" / "deep-filter-0.5.6-x86_64-pc-windows-msvc.exe"

LEVEL_ATTEN_LIMITS = {
    "light": 12,
    "balanced": 24,
    "strong": 100,
}


class SpeechPreservingEnhancer:
    """
    Offline, CPU-only, speech-preserving audio enhancement pipeline:
    - Silero VAD (ONNX) for conservative speech-region protection
    - DeepFilterNet 0.5.6 standalone binary with Light / Balanced / Strong attenuation limits
    - pyloudnorm ITU-R BS.1770 LUFS loudness & -1 dBTP true-peak ceiling
    - Automatic Speech Preservation Validation with rollback to lower level or original
    """

    _instance = None

    def __init__(self):
        self._vad_model = None

    @classmethod
    def get_instance(cls) -> "SpeechPreservingEnhancer":
        if cls._instance is None:
            cls._instance = SpeechPreservingEnhancer()
        return cls._instance

    def _get_vad_model(self):
        if self._vad_model is None:
            from silero_vad import load_silero_vad
            self._vad_model = load_silero_vad(onnx=True)
        return self._vad_model

    def detect_speech_regions(self, audio_path: str) -> Dict[str, Any]:
        """Runs Silero VAD ONNX at 16 kHz with conservative thresholds to protect quiet speech."""
        import torch
        from silero_vad import get_speech_timestamps

        y16, _ = librosa.load(str(audio_path), sr=16000, mono=True)
        total_dur = len(y16) / 16000.0
        if len(y16) < 1600:
            return {"segments": [], "speech_duration": 0.0, "silence_duration": total_dur, "speech_ratio": 0.0}

        model = self._get_vad_model()
        wav_tensor = torch.from_numpy(y16.astype(np.float32))
        timestamps = get_speech_timestamps(
            wav_tensor,
            model,
            sampling_rate=16000,
            threshold=0.35,            # Conservative: preserves quiet speech & soft consonants
            min_speech_duration_ms=140,
            min_silence_duration_ms=220,
            speech_pad_ms=220,         # Generous boundary padding
            return_seconds=True,
        )
        speech_dur = sum(max(0.0, float(t["end"]) - float(t["start"])) for t in timestamps)
        speech_dur = min(speech_dur, total_dur)
        return {
            "segments": [{"start": round(float(t["start"]), 3), "end": round(float(t["end"]), 3)} for t in timestamps],
            "speech_duration": round(speech_dur, 2),
            "silence_duration": round(max(0.0, total_dur - speech_dur), 2),
            "speech_ratio": round(speech_dur / max(total_dur, 1e-4), 3),
        }

    def inspect_audio(self, audio_path: str) -> Dict[str, Any]:
        """Comprehensive read-only inspection of sample rate, loudness (LUFS), peak, noise floor, and VAD."""
        audio_path = ensure_wav_path(audio_path)
        info = sf.info(str(audio_path))
        y, sr = sf.read(str(audio_path), dtype="float32")
        if y.ndim > 1:
            y_mono = np.mean(y, axis=1)
            channels = y.shape[1]
        else:
            y_mono = y
            channels = 1

        duration = len(y_mono) / float(sr)
        peak = float(np.max(np.abs(y_mono))) if len(y_mono) > 0 else 0.0
        peak_dbfs = round(20.0 * np.log10(max(peak, 1e-9)), 2)
        rms = float(np.sqrt(np.mean(y_mono ** 2))) if len(y_mono) > 0 else 0.0
        rms_dbfs = round(20.0 * np.log10(max(rms, 1e-9)), 2)
        clips = int(np.sum(np.abs(y_mono) >= 0.99))

        # Integrated LUFS via pyloudnorm
        lufs = -70.0
        try:
            meter = pyln.Meter(sr)
            if duration >= 0.45:
                lufs = round(float(meter.integrated_loudness(y_mono)), 2)
        except Exception:
            pass

        # Estimate noise floor (10th percentile 20ms frame RMS)
        fl = max(1, int(sr * 0.02))
        frame_rms = [
            float(np.sqrt(np.mean(y_mono[i : i + fl] ** 2)))
            for i in range(0, max(len(y_mono) - fl, 1), fl)
        ]
        nf_dbfs = round(20.0 * np.log10(max(float(np.percentile(frame_rms, 10)), 1e-9)), 2) if frame_rms else -90.0

        vad = self.detect_speech_regions(str(audio_path))
        return {
            "sample_rate": int(sr),
            "channels": int(channels),
            "subtype": info.subtype,
            "duration": float(round(duration, 2)),
            "peak_dbfs": float(peak_dbfs),
            "rms_dbfs": float(rms_dbfs),
            "integrated_lufs": float(lufs),
            "noise_floor_dbfs": float(nf_dbfs),
            "clipping_samples": int(clips),
            "vad": vad,
        }

    @staticmethod
    def normalize_lufs(audio: np.ndarray, sr: int, target_lufs: float = -18.0, ceiling_db: float = -1.0) -> np.ndarray:
        """Normalizes integrated loudness via pyloudnorm with soft-knee limiting and -1 dBTP peak ceiling."""
        if len(audio) == 0:
            return audio
        audio = audio.astype(np.float32)
        if len(audio) >= int(sr * 0.45):
            try:
                meter = pyln.Meter(sr)
                cur_lufs = float(meter.integrated_loudness(audio))
                if np.isfinite(cur_lufs) and cur_lufs > -65.0:
                    gain_db = max(-12.0, min(18.0, target_lufs - cur_lufs))
                    audio = audio * (10.0 ** (gain_db / 20.0))
            except Exception:
                pass
        ceiling_lin = 10.0 ** (ceiling_db / 20.0)
        # Soft-knee limiting above 0.72 * ceiling so a single transient doesn't block LUFS gain
        knee = ceiling_lin * 0.72
        abs_a = np.abs(audio)
        over = abs_a > knee
        if np.any(over):
            excess = abs_a[over] - knee
            compressed = knee + (ceiling_lin - knee) * np.tanh(excess / max(ceiling_lin - knee, 1e-4))
            audio[over] = np.sign(audio[over]) * compressed
        return np.clip(audio, -ceiling_lin, ceiling_lin).astype(np.float32)

    def _run_deepfilter(self, input_wav: str, out_wav: str, level: str = "balanced") -> bool:
        """Runs standalone DeepFilterNet 0.5.6 binary on 48kHz audio and writes result to out_wav."""
        if not DEEPFILTER_EXE.exists():
            return False
        atten_db = LEVEL_ATTEN_LIMITS.get(level, 24)
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_in = Path(tmpdir) / "in_48k.wav"
            tmp_out_dir = Path(tmpdir) / "out"
            tmp_out_dir.mkdir(parents=True, exist_ok=True)

            y, orig_sr = sf.read(str(input_wav), dtype="float32")
            if y.ndim > 1:
                y = np.mean(y, axis=1)
            y48 = librosa.resample(y, orig_sr=orig_sr, target_sr=48000) if orig_sr != 48000 else y
            sf.write(str(tmp_in), y48, 48000, subtype="PCM_16")

            cmd = [str(DEEPFILTER_EXE), "-D", "-a", str(atten_db), "-o", str(tmp_out_dir), str(tmp_in)]
            if level == "strong":
                cmd.insert(1, "--pf")

            res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            produced = tmp_out_dir / "in_48k.wav"
            if res.returncode != 0 or not produced.exists():
                logger.warning(f"DeepFilterNet failed (code={res.returncode}): {res.stderr}")
                return False

            y_df, _ = sf.read(str(produced), dtype="float32")
            y_out = librosa.resample(y_df, orig_sr=48000, target_sr=orig_sr) if orig_sr != 48000 else y_df
            sf.write(str(out_wav), y_out.astype(np.float32), orig_sr, subtype="PCM_16")
            return True

    def _collapse_excess_silence_vad(self, audio_path: str, out_path: str, max_pause_sec: float = 1.2, keep_pause_sec: float = 0.40):
        """
        Shortens ONLY excessively long pauses (>1.2s) down to 0.40s using Silero VAD segments
        with generous padding. Never cuts short pauses or quiet speech.
        """
        y, sr = sf.read(str(audio_path), dtype="float32")
        if y.ndim > 1:
            y = np.mean(y, axis=1)
        vad = self.detect_speech_regions(audio_path)
        segs = vad["segments"]
        if not segs:
            sf.write(str(out_path), y, sr, subtype="PCM_16")
            return

        # Merge segments separated by <= max_pause_sec so natural rhythm stays completely intact
        merged: List[List[float]] = []
        for s in segs:
            if not merged or (s["start"] - merged[-1][1]) > max_pause_sec:
                merged.append([s["start"], s["end"]])
            else:
                merged[-1][1] = max(merged[-1][1], s["end"])

        pause_gap = np.zeros(int(keep_pause_sec * sr), dtype=np.float32)
        pieces: List[np.ndarray] = []
        for idx, (st, en) in enumerate(merged):
            i0 = max(0, int(st * sr))
            i1 = min(len(y), int(en * sr))
            if i1 > i0:
                pieces.append(y[i0:i1])
                if idx < len(merged) - 1:
                    pieces.append(pause_gap)

        joined = np.concatenate(pieces) if pieces else y
        sf.write(str(out_path), joined.astype(np.float32), sr, subtype="PCM_16")

    def validate_speech_preservation(self, orig_path: str, enh_path: str) -> Dict[str, Any]:
        """
        Validates that enhancement did NOT remove spoken words or quiet syllables.
        Rejects enhanced audio if Silero VAD speech duration drops > 10%.
        """
        orig_info = self.inspect_audio(orig_path)
        enh_info = self.inspect_audio(enh_path)

        orig_sp = max(orig_info["vad"]["speech_duration"], 0.1)
        enh_sp = enh_info["vad"]["speech_duration"]
        retention = round(min(100.0, (enh_sp / orig_sp) * 100.0), 1)
        noise_drop_db = round(orig_info["noise_floor_dbfs"] - enh_info["noise_floor_dbfs"], 1)

        warnings: List[str] = []
        passed = True
        if retention < 90.0:
            passed = False
            warnings.append(f"Speech retention dropped to {retention}% (<90%); suppression may have clipped quiet speech.")
        if enh_info["clipping_samples"] > 0:
            warnings.append(f"Detected {enh_info['clipping_samples']} clipped samples after mastering.")

        return {
            "validation_passed": passed,
            "speech_retention_pct": retention,
            "noise_reduction_db": noise_drop_db,
            "warnings": warnings,
            "original": orig_info,
            "enhanced": enh_info,
        }

    def enhance_with_preservation(
        self,
        input_path: str,
        output_path: str,
        level: str = "balanced",
        target_lufs: float = -18.0,
        collapse_long_pauses: bool = True,
    ) -> Dict[str, Any]:
        """
        Full speech-preserving enhancement with automatic rollback:
        Tries requested level -> if validation fails, steps down (strong -> balanced -> light -> original).
        Never overwrites input_path.
        """
        input_path = ensure_wav_path(input_path)
        t0 = time.time()
        level = level if level in LEVEL_ATTEN_LIMITS else "balanced"
        fallback_chain = {
            "strong": ["strong", "balanced", "light"],
            "balanced": ["balanced", "light"],
            "light": ["light"],
        }[level]

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        rolled_back = False
        chosen_level = level
        validation: Dict[str, Any] = {}

        with tempfile.TemporaryDirectory() as tmpdir:
            for idx, try_lvl in enumerate(fallback_chain):
                df_wav = Path(tmpdir) / f"df_{try_lvl}.wav"
                ok = self._run_deepfilter(str(input_path), str(df_wav), level=try_lvl)
                if not ok:
                    continue

                if collapse_long_pauses:
                    vad_wav = Path(tmpdir) / f"vad_{try_lvl}.wav"
                    self._collapse_excess_silence_vad(str(df_wav), str(vad_wav))
                else:
                    vad_wav = df_wav

                y_fin, sr_fin = sf.read(str(vad_wav), dtype="float32")
                y_norm = self.normalize_lufs(y_fin, sr_fin, target_lufs=target_lufs, ceiling_db=-1.0)
                sf.write(str(output_path), y_norm, sr_fin, subtype="PCM_16")

                validation = self.validate_speech_preservation(str(input_path), str(output_path))
                if validation["validation_passed"]:
                    chosen_level = try_lvl
                    rolled_back = idx > 0
                    break
                else:
                    rolled_back = True

            # If all enhancement levels failed preservation check, safely fall back to original (LUFS-normalized)
            if not validation or not validation.get("validation_passed", False):
                chosen_level = "original_fallback"
                rolled_back = True
                y_orig, sr_orig = sf.read(str(input_path), dtype="float32")
                if y_orig.ndim > 1:
                    y_orig = np.mean(y_orig, axis=1)
                y_norm = self.normalize_lufs(y_orig, sr_orig, target_lufs=target_lufs, ceiling_db=-1.0)
                sf.write(str(output_path), y_norm, sr_orig, subtype="PCM_16")
                validation = self.validate_speech_preservation(str(input_path), str(output_path))

        return {
            "output_path": str(output_path),
            "requested_level": level,
            "level_used": chosen_level,
            "rolled_back": rolled_back,
            "processing_time_sec": round(time.time() - t0, 2),
            **validation,
        }


speech_enhancer = SpeechPreservingEnhancer.get_instance()
