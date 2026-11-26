import logging
from pathlib import Path
from typing import Optional, Union
import numpy as np
import soundfile as sf

logger = logging.getLogger(__name__)


def decode_to_pcm_wav(
    src_path: Union[str, Path],
    dst_wav_path: Optional[Union[str, Path]] = None,
    target_sr: int = 24000
) -> Path:
    """
    Decodes any audio container (.webm, .m4a, .mp3, .ogg, .flac, .aac)
    to a standard, seekable 16-bit PCM WAV using PyAV, with librosa fallback.
    Guarantees valid container headers and exact duration metadata for HTML5 audio players.
    """
    src = Path(src_path).resolve()
    if not src.exists():
        raise FileNotFoundError(f"Source audio file not found: {src}")

    if dst_wav_path is None:
        dst = src.with_suffix(".wav")
    else:
        dst = Path(dst_wav_path).resolve()

    dst.parent.mkdir(parents=True, exist_ok=True)

    # 1. Primary decoder: PyAV
    try:
        import av
        container = av.open(str(src))
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            container.close()
            raise ValueError(f"No audio streams found in container: {src}")

        stream = audio_streams[0]
        resampler = av.AudioResampler(format="flt", layout="mono", rate=target_sr)
        chunks = []

        for frame in container.decode(stream):
            for resampled in resampler.resample(frame):
                chunks.append(resampled.to_ndarray().reshape(-1))

        # Flush resampler buffer
        for resampled in resampler.resample(None):
            chunks.append(resampled.to_ndarray().reshape(-1))

        container.close()

        audio = np.concatenate(chunks) if chunks else np.zeros(int(target_sr * 0.1), dtype=np.float32)
        sf.write(str(dst), audio.astype(np.float32), target_sr, subtype="PCM_16")
        logger.info(f"PyAV successfully converted '{src.name}' -> '{dst.name}' ({len(audio)/target_sr:.2f}s, {target_sr}Hz)")
        return dst
    except Exception as av_err:
        logger.warning(f"PyAV conversion failed for '{src}': {av_err}. Trying librosa fallback...")

    # 2. Secondary fallback: librosa
    try:
        import librosa
        y, sr = librosa.load(str(src), sr=target_sr, mono=True)
        sf.write(str(dst), y.astype(np.float32), target_sr, subtype="PCM_16")
        logger.info(f"Librosa fallback successfully converted '{src.name}' -> '{dst.name}'")
        return dst
    except Exception as lib_err:
        logger.error(f"Failed to decode audio '{src}' with both PyAV and Librosa: {lib_err}")
        raise RuntimeError(f"Unable to decode audio file format: {src.name} ({lib_err})")


def ensure_wav_path(path_str_or_path: Union[str, Path], target_sr: int = 24000) -> str:
    """
    Validates that the given audio path is a readable PCM WAV file.
    If it is a .webm, .m4a, or other non-WAV format (or if soundfile cannot open it),
    it transparently locates or converts it to a clean .wav file and returns the valid path.
    """
    if not path_str_or_path:
        return ""

    src = Path(path_str_or_path)
    if not src.exists():
        # Check if the .wav version already exists (e.g. caller passed .webm but .wav was created)
        candidate_wav = src.with_suffix(".wav")
        if candidate_wav.exists():
            return str(candidate_wav)
        return str(src)

    # If it has a .wav extension, check if soundfile can open it directly
    if src.suffix.lower() == ".wav":
        try:
            sf.info(str(src))
            return str(src)
        except Exception as e:
            logger.warning(f"Existing .wav file '{src.name}' has invalid headers ({e}), re-encoding...")

    # For non-WAV files or damaged WAVs, check if clean sibling .wav exists
    sibling_wav = src.with_suffix(".wav")
    if sibling_wav.exists() and sibling_wav != src:
        try:
            sf.info(str(sibling_wav))
            return str(sibling_wav)
        except Exception:
            pass

    # Convert to valid PCM WAV
    converted_wav = decode_to_pcm_wav(src, sibling_wav, target_sr=target_sr)
    return str(converted_wav)


def validate_synthesized_speech(
    audio_or_path: Union[str, Path, np.ndarray],
    sr: int = 24000,
    min_duration: float = 0.15,
) -> tuple[bool, str, dict]:
    """
    Verifies that synthesized audio is valid audible speech — not empty, silent,
    corrupted, or a constant-frequency tone/beep from flow-matching collapse.
    Returns (is_valid, reason, metrics).
    """
    if isinstance(audio_or_path, (str, Path)):
        p = Path(audio_or_path)
        if not p.exists() or p.stat().st_size < 100:
            return False, "Generated audio file is missing or empty", {}
        y, sr = sf.read(str(p), dtype="float32")
    else:
        y = np.asarray(audio_or_path, dtype=np.float32)

    if y.ndim > 1:
        y = np.mean(y, axis=1)

    if len(y) == 0 or not np.all(np.isfinite(y)):
        return False, "Generated audio contains NaN/Inf or zero samples", {}

    duration = len(y) / float(sr)
    rms = float(np.sqrt(np.mean(y ** 2)))
    peak = float(np.max(np.abs(y)))

    metrics = {
        "duration": round(duration, 3),
        "rms": round(rms, 5),
        "peak": round(peak, 5),
        "rms_cv": 0.0,
    }

    if duration < min_duration:
        return False, f"Generated audio too short ({duration:.2f}s)", metrics

    if rms < 0.002 or peak < 0.01:
        return False, "Generated audio is silent or near-zero amplitude", metrics

    # Detect constant-tone / beep collapse using 50ms frame RMS coefficient of variation
    hop = max(1, int(sr * 0.05))
    if len(y) >= hop * 4:
        frms = np.array([float(np.sqrt(np.mean(y[i:i + hop] ** 2))) for i in range(0, len(y) - hop + 1, hop)])
        mean_frms = float(np.mean(frms))
        rms_cv = float(np.std(frms) / max(mean_frms, 1e-8))
        metrics["rms_cv"] = round(rms_cv, 4)
        if duration >= 0.8 and rms_cv < 0.08:
            return False, f"Generated audio collapsed to a constant tone/beep (rms_cv={rms_cv:.4f})", metrics

    return True, "ok", metrics
