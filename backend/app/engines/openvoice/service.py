import os
import time
import logging
from pathlib import Path
from typing import List, Union, Tuple, Optional, Callable
import torch
import soundfile as sf
import librosa
import numpy as np
from ...core.config import MODELS_DIR, STORAGE_DIR

logger = logging.getLogger(__name__)

def master_cloned_audio(audio_path: str):
    """
    Applies broadcast audio mastering via Spotify Pedalboard (falls back to Butterworth highpass):
    1. 75Hz Highpass filter to eliminate sub-bass rumble & DC offset.
    2. Presence EQ (+1.5dB @ 3.2kHz), subtle broadcast compression & -1.0 dBFS limiter.
    """
    try:
        y, sr = sf.read(audio_path, dtype='float32')
        if len(y) > 0 and sr > 0:
            try:
                from ..xtts.service import master_output_audio
                y_clean = master_output_audio(y, sr)
            except Exception:
                import scipy.signal
                b, a = scipy.signal.butter(2, 80.0 / (sr / 2.0), btype='high')
                y_clean = scipy.signal.filtfilt(b, a, y)
                peak = float(np.max(np.abs(y_clean)))
                if peak > 1e-4:
                    y_clean = (y_clean / peak) * 0.89
            sf.write(audio_path, y_clean.astype(np.float32), sr)
    except Exception as e:
        logger.warning(f"Mastering post-filter skipped: {e}")

class OpenVoiceService:
    _instance = None

    def __init__(self):
        self.converter = None
        self.config_path = MODELS_DIR / "openvoice" / "checkpoints" / "converter" / "config.json"
        self.checkpoint_path = MODELS_DIR / "openvoice" / "checkpoints" / "converter" / "checkpoint.pth"
        self.is_loaded = False
        self.device = "cpu"

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = OpenVoiceService()
        return cls._instance

    def load_model(self):
        if self.is_loaded and self.converter is not None:
            return
        
        if not self.config_path.exists() or not self.checkpoint_path.exists():
            raise FileNotFoundError("OpenVoice converter files are missing from models/openvoice.")

        logger.info("Loading OpenVoice ToneColorConverter on CPU...")
        t0 = time.time()
        from .api import ToneColorConverter
        converter = ToneColorConverter(str(self.config_path), device=self.device, enable_watermark=False)
        converter.load_ckpt(str(self.checkpoint_path))
        self.converter = converter
        self.is_loaded = True
        logger.info(f"OpenVoice ToneColorConverter loaded in {time.time()-t0:.2f}s.")

    def unload_model(self):
        self.converter = None
        self.is_loaded = False
        import gc
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        logger.info("OpenVoice ToneColorConverter unloaded from memory.")

    def extract_speaker_embedding(
        self,
        reference_audio_paths: Union[str, Path, List[Union[str, Path]]],
        save_path: Optional[Union[str, Path]] = None
    ) -> torch.Tensor:
        """
        Extracts the speaker timbre and tone-color embedding from reference audio file(s).
        Returns a (1, 256, 1) tensor and optionally persists it to disk.
        """
        if not self.is_loaded or self.converter is None:
            self.load_model()

        if isinstance(reference_audio_paths, (str, Path)):
            ref_list = [str(reference_audio_paths)]
        else:
            ref_list = [str(p) for p in reference_audio_paths]

        t0 = time.time()
        logger.info(f"Extracting speaker embedding from {len(ref_list)} reference audio file(s)...")
        se_tensor = self.converter.extract_se(ref_list)
        logger.info(f"Speaker embedding extracted in {time.time()-t0:.2f}s, shape: {se_tensor.shape}")

        if save_path:
            save_path = Path(save_path)
            save_path.parent.mkdir(parents=True, exist_ok=True)
            torch.save(se_tensor.cpu(), str(save_path))
            logger.info(f"Saved speaker embedding to {save_path}")

        return se_tensor

    def clone_voice(
        self,
        base_audio_path: Union[str, Path],
        target_se: Union[torch.Tensor, str, Path],
        output_audio_path: Union[str, Path],
        source_se: Optional[torch.Tensor] = None,
        tau: float = 0.25,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[str, float]:
        """
        Applies tone-color transfer in memory-safe 20s chunks to refine synthesized speech
        with target speaker vocal resonance and timbre without RAM spikes on long scripts.
        Returns: (output_path, duration_seconds)
        """
        import uuid
        if not self.is_loaded or self.converter is None:
            self.load_model()

        base_audio_path = str(base_audio_path)
        output_audio_path = str(output_audio_path)
        Path(output_audio_path).parent.mkdir(parents=True, exist_ok=True)

        # Load target SE if provided as path
        if isinstance(target_se, (str, Path)):
            target_se = torch.load(str(target_se), map_location=self.device)

        # Extract source SE if not provided
        if source_se is None:
            source_se = self.converter.extract_se(base_audio_path)

        t0 = time.time()
        y_src, sr_src = librosa.load(base_audio_path, sr=22050, mono=True)
        chunk_sec = 20.0
        chunk_samples = int(chunk_sec * sr_src)

        if len(y_src) <= int(chunk_samples * 1.25):
            if cancel_check and cancel_check():
                raise InterruptedError("Voice cloning conversion cancelled by user.")
            if progress_callback:
                progress_callback(0, 1, "Refining voice timbre & vocal harmonics...")
            logger.info(f"Applying voice cloning to {base_audio_path} with tau={tau}...")
            self.converter.convert(
                audio_src_path=base_audio_path,
                src_se=source_se,
                tgt_se=target_se,
                output_path=output_audio_path,
                tau=tau
            )
            if progress_callback:
                progress_callback(1, 1, "Applying broadcast studio mastering...")
        else:
            # Split long audio at low-energy breath/pause boundaries around ~20s marks so CPU RAM stays bounded & seams stay seamless
            split_points = [0]
            pos = 0
            while len(y_src) - pos > int(chunk_samples * 1.25):
                win_start = pos + int(16.0 * sr_src)
                win_end = min(len(y_src), pos + int(24.0 * sr_src))
                sub = y_src[win_start:win_end]
                if len(sub) > int(sr_src * 0.1):
                    win_n = int(sr_src * 0.04)
                    hop_n = int(sr_src * 0.02)
                    rms_env = librosa.feature.rms(y=sub, frame_length=win_n, hop_length=hop_n)[0]
                    min_idx = int(np.argmin(rms_env))
                    cut = win_start + min_idx * hop_n + win_n // 2
                else:
                    cut = pos + chunk_samples
                split_points.append(cut)
                pos = cut
            split_points.append(len(y_src))

            total_chunks = len(split_points) - 1
            tmp_dir = Path(output_audio_path).parent / f"_ov_tmp_{uuid.uuid4().hex[:6]}"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            converted_parts = []
            try:
                for i in range(total_chunks):
                    if cancel_check and cancel_check():
                        raise InterruptedError("Voice cloning conversion cancelled by user.")
                    if progress_callback:
                        progress_callback(
                            i,
                            total_chunks,
                            f"Refining speaker tone color chunk {i + 1}/{total_chunks}..."
                        )
                    s_idx = split_points[i]
                    e_idx = split_points[i + 1]
                    c_in = tmp_dir / f"in_{i}.wav"
                    c_out = tmp_dir / f"out_{i}.wav"
                    sf.write(str(c_in), y_src[s_idx:e_idx].astype(np.float32), sr_src)
                    self.converter.convert(
                        audio_src_path=str(c_in),
                        src_se=source_se,
                        tgt_se=target_se,
                        output_path=str(c_out),
                        tau=tau
                    )
                    part_y, _ = sf.read(str(c_out), dtype="float32")
                    converted_parts.append(part_y)
                full_out = np.concatenate(converted_parts).astype(np.float32) if converted_parts else y_src
                sf.write(output_audio_path, full_out, self.converter.hps.data.sampling_rate)
            finally:
                import shutil
                shutil.rmtree(tmp_dir, ignore_errors=True)

        elapsed = time.time() - t0

        # Apply broadcast mastering (50Hz highpass + presence EQ + peak normalization)
        master_cloned_audio(output_audio_path)

        info = sf.info(output_audio_path)
        logger.info(f"Cloned audio saved to {output_audio_path} ({info.duration:.2f}s, RTF: {elapsed/max(info.duration, 0.01):.2f})")

        return output_audio_path, info.duration

openvoice_service = OpenVoiceService.get_instance()
