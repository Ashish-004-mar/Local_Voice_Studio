import os
import subprocess
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import soundfile as sf
import librosa

from ..core.config import FFMPEG_EXE, EXPORTS_DIR, CACHE_DIR

logger = logging.getLogger(__name__)

class AudioService:
    @staticmethod
    def get_waveform_peaks(audio_path: str, num_peaks: int = 200) -> List[float]:
        """Generates normalized peak values (0.0 - 1.0) for waveform visualization in the frontend."""
        audio_path = str(audio_path)
        y, sr = librosa.load(audio_path, sr=8000, mono=True)
        if len(y) == 0:
            return [0.0] * num_peaks

        chunk_size = max(1, len(y) // num_peaks)
        peaks = []
        for i in range(num_peaks):
            start = i * chunk_size
            end = min(len(y), (i + 1) * chunk_size)
            chunk = y[start:end]
            if len(chunk) > 0:
                peaks.append(float(np.max(np.abs(chunk))))
            else:
                peaks.append(0.0)

        # Normalize peaks to max 1.0
        max_val = max(peaks) if peaks else 1.0
        if max_val > 0:
            peaks = [round(p / max_val, 3) for p in peaks]
        return peaks

    @staticmethod
    def trim_audio(audio_path: str, output_path: str, start_sec: float, end_sec: float) -> str:
        """Trims audio between start_sec and end_sec."""
        y, sr = librosa.load(audio_path, sr=None, mono=False)
        start_sample = int(start_sec * sr)
        end_sample = int(end_sec * sr)
        
        if y.ndim > 1:
            y_trimmed = y[:, start_sample:end_sample]
        else:
            y_trimmed = y[start_sample:end_sample]

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        sf.write(output_path, y_trimmed.T if y.ndim > 1 else y_trimmed, sr)
        return output_path

    @staticmethod
    def insert_silence(audio_path: str, output_path: str, at_sec: float, duration_sec: float) -> str:
        """Inserts silence at a specific timestamp."""
        y, sr = librosa.load(audio_path, sr=None, mono=True)
        insert_idx = int(at_sec * sr)
        silence_samples = int(duration_sec * sr)
        silence = np.zeros(silence_samples, dtype=np.float32)

        y_out = np.concatenate([y[:insert_idx], silence, y[insert_idx:]])
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        sf.write(output_path, y_out, sr)
        return output_path

    @staticmethod
    def apply_fade(audio_path: str, output_path: str, fade_in_sec: float = 0.0, fade_out_sec: float = 0.0) -> str:
        """Applies smooth linear fade-in and/or fade-out."""
        y, sr = librosa.load(audio_path, sr=None, mono=True)
        total_samples = len(y)

        if fade_in_sec > 0:
            fade_in_len = min(total_samples, int(fade_in_sec * sr))
            fade_curve = np.linspace(0.0, 1.0, fade_in_len)
            y[:fade_in_len] *= fade_curve

        if fade_out_sec > 0:
            fade_out_len = min(total_samples, int(fade_out_sec * sr))
            fade_curve = np.linspace(1.0, 0.0, fade_out_len)
            y[-fade_out_len:] *= fade_curve

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        sf.write(output_path, y, sr)
        return output_path

    @staticmethod
    def normalize_audio(audio_path: str, output_path: str, target_peak_db: float = -1.0) -> str:
        """Peak normalizes audio to target peak in dB (default -1.0 dB to prevent clipping)."""
        y, sr = librosa.load(audio_path, sr=None, mono=True)
        peak = np.max(np.abs(y))
        if peak > 0:
            target_amplitude = 10.0 ** (target_peak_db / 20.0)
            y_norm = (y / peak) * target_amplitude
        else:
            y_norm = y

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        sf.write(output_path, y_norm, sr)
        return output_path

    @staticmethod
    def mix_multi_track(
        voice_path: str,
        bgm_path: Optional[str] = None,
        sfx_path: Optional[str] = None,
        voice_vol: float = 1.0,
        bgm_vol: float = 0.25,
        sfx_vol: float = 0.5,
        output_path: Optional[str] = None
    ) -> str:
        """
        Mixes voice track, optional background music, and optional sound effects.
        Loops or trims BGM to match voice duration, with volume balancing.
        """
        y_voice, sr = librosa.load(voice_path, sr=44100, mono=True)
        mixed = y_voice * voice_vol
        voice_len = len(mixed)

        if bgm_path and os.path.exists(bgm_path):
            y_bgm, _ = librosa.load(bgm_path, sr=sr, mono=True)
            # Loop BGM if shorter than voice, or trim if longer
            if len(y_bgm) < voice_len:
                repeats = int(np.ceil(voice_len / len(y_bgm)))
                y_bgm = np.tile(y_bgm, repeats)[:voice_len]
            else:
                y_bgm = y_bgm[:voice_len]
            
            # Subtle fade-out on BGM at the end of speech
            fade_samples = min(int(sr * 2.0), voice_len)
            y_bgm[-fade_samples:] *= np.linspace(1.0, 0.0, fade_samples)
            mixed += y_bgm * bgm_vol

        if sfx_path and os.path.exists(sfx_path):
            y_sfx, _ = librosa.load(sfx_path, sr=sr, mono=True)
            sfx_len = min(voice_len, len(y_sfx))
            mixed[:sfx_len] += y_sfx[:sfx_len] * sfx_vol

        # Ensure no clipping after mix
        peak = np.max(np.abs(mixed))
        if peak > 0.95:
            mixed = (mixed / peak) * 0.95

        if not output_path:
            output_path = str(CACHE_DIR / "mixed_preview.wav")
        
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        sf.write(output_path, mixed, sr, subtype='PCM_16')
        return output_path

    @staticmethod
    def export_audio(
        input_audio_path: str,
        export_format: str = "wav",
        sample_rate: int = 48000,
        bit_depth: int = 24,
        bitrate: str = "320k",
        channels: int = 2,
        normalize_lufs: Optional[float] = -14.0,
        output_filename: Optional[str] = None
    ) -> str:
        """
        Uses local FFmpeg binary to export professional broadcast-ready audio.
        Supports WAV, MP3, FLAC, OGG with YouTube documentary specs.
        """
        input_audio_path = str(input_audio_path)
        if not output_filename:
            base_name = Path(input_audio_path).stem
            output_filename = f"{base_name}_export.{export_format.lower()}"

        out_path = str(EXPORTS_DIR / output_filename)
        
        cmd = [str(FFMPEG_EXE), "-y", "-i", input_audio_path]

        # Audio filters: optional loudness normalization (EBU R128 to -14 LUFS for YouTube)
        filters = []
        if normalize_lufs is not None:
            filters.append(f"loudnorm=I={normalize_lufs}:LRA=7:TP=-1.5")
        
        if filters:
            cmd.extend(["-af", ",".join(filters)])

        cmd.extend(["-ar", str(sample_rate)])
        cmd.extend(["-ac", str(channels)])

        # Format specific encoding
        fmt = export_format.lower()
        if fmt == "wav":
            if bit_depth == 24:
                cmd.extend(["-c:a", "pcm_s24le"])
            else:
                cmd.extend(["-c:a", "pcm_s16le"])
        elif fmt == "mp3":
            cmd.extend(["-c:a", "libmp3lame", "-b:a", bitrate])
        elif fmt == "flac":
            cmd.extend(["-c:a", "flac"])
        elif fmt == "ogg":
            cmd.extend(["-c:a", "libvorbis", "-q:a", "6"])

        cmd.append(out_path)
        logger.info(f"Running FFmpeg export: {' '.join(cmd)}")
        
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode != 0:
            logger.error(f"FFmpeg export failed: {result.stderr}")
            raise RuntimeError(f"FFmpeg export failed: {result.stderr[:200]}")

        logger.info(f"Exported successfully to {out_path}")
        return out_path

audio_service = AudioService()
