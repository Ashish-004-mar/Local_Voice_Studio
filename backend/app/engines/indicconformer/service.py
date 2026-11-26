import gc
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import soundfile as sf

from ...core.config import MODELS_DIR
from ..whisper.service import format_timestamp_srt, format_timestamp_vtt

logger = logging.getLogger(__name__)


class IndicConformerService:
    """
    Offline ONNX Runtime adapter for AI4Bharat IndicConformer Hindi ASR.
    Runs via onnxruntime on CPU with zero NeMo/Linux dependencies.
    """

    _instance = None

    def __init__(self):
        self.model_dir = MODELS_DIR / "indicconformer" / "hi"
        self.onnx_path = self.model_dir / "model.onnx"
        self.vocab_path = self.model_dir / "vocab.json"
        self.session = None
        self.vocab: List[str] = []
        self.blank_id: int = 0
        self.is_loaded = False

    @classmethod
    def get_instance(cls) -> "IndicConformerService":
        if cls._instance is None:
            cls._instance = IndicConformerService()
        return cls._instance

    def is_available(self) -> bool:
        return (
            self.onnx_path.exists()
            and self.onnx_path.stat().st_size > 100_000_000
            and self.vocab_path.exists()
        )

    def load_model(self):
        if self.is_loaded and self.session is not None:
            return
        if not self.is_available():
            raise FileNotFoundError(f"IndicConformer Hindi ONNX files missing in {self.model_dir}")

        try:
            import psutil
            if psutil.virtual_memory().percent > 75.0:
                from ..indicf5.service import indicf5_service
                from ..xtts.service import xtts_service
                if indicf5_service.is_loaded:
                    indicf5_service.unload_model()
                if xtts_service.is_loaded:
                    xtts_service.unload_model()
        except Exception:
            pass

        import onnxruntime as ort

        t0 = time.time()
        logger.info(f"Loading IndicConformer Hindi ONNX from {self.onnx_path}...")
        with open(self.vocab_path, "r", encoding="utf-8") as f:
            self.vocab = json.load(f)

        opts = ort.SessionOptions()
        opts.inter_op_num_threads = 2
        opts.intra_op_num_threads = 4
        self.session = ort.InferenceSession(str(self.onnx_path), opts, providers=["CPUExecutionProvider"])

        # CTC blank is either last index (len(vocab)) if output dim == len(vocab)+1, else index 0 (<unk>/<blk>)
        out_shape = self.session.get_outputs()[0].shape
        out_dim = out_shape[-1] if out_shape and isinstance(out_shape[-1], int) else len(self.vocab)
        self.blank_id = len(self.vocab) if out_dim > len(self.vocab) else 0
        self.is_loaded = True
        logger.info(f"IndicConformer Hindi ONNX loaded in {time.time() - t0:.2f}s (vocab={len(self.vocab)}, blank_id={self.blank_id}).")

    def unload_model(self):
        self.session = None
        self.is_loaded = False
        gc.collect()
        logger.info("IndicConformer Hindi ONNX unloaded from memory.")

    @staticmethod
    def _extract_log_mel(audio: np.ndarray, sr: int = 16000) -> np.ndarray:
        """
        Extracts 80-channel NeMo-compatible log-mel filterbank features (16kHz, 25ms win, 10ms hop).
        """
        import librosa

        if sr != 16000:
            audio = librosa.resample(audio.astype(np.float32), orig_sr=sr, target_sr=16000)
        else:
            audio = audio.astype(np.float32)

        # Pre-emphasis (0.97)
        audio = np.append(audio[0], audio[1:] - 0.97 * audio[:-1]) if len(audio) > 1 else audio
        mel = librosa.feature.melspectrogram(
            y=audio,
            sr=16000,
            n_fft=512,
            win_length=400,
            hop_length=160,
            n_mels=80,
            fmin=0.0,
            fmax=8000.0,
            htk=False,
        )
        log_mel = np.log(np.maximum(mel, 1e-10))
        # Per-feature normalization
        mean = np.mean(log_mel, axis=1, keepdims=True)
        std = np.std(log_mel, axis=1, keepdims=True) + 1e-5
        norm_mel = (log_mel - mean) / std
        return norm_mel[np.newaxis, :, :].astype(np.float32)  # (1, 80, T)

    def _ctc_decode(self, logits: np.ndarray) -> str:
        # logits: (1, T, V) or (T, V)
        if logits.ndim == 3:
            logits = logits[0]
        ids = np.argmax(logits, axis=-1).tolist()
        pieces: List[str] = []
        prev = None
        for idx in ids:
            if idx != prev and idx != self.blank_id and 0 <= idx < len(self.vocab):
                tok = self.vocab[idx]
                if tok not in ("<unk>", "<pad>", "<s>", "</s>", "<blk>"):
                    pieces.append(tok)
            prev = idx
        text = "".join(pieces).replace("▁", " ").strip()
        return text

    def transcribe(
        self,
        audio_path: str,
        language: str = "hi",
        script_type: str = "devanagari",
    ) -> Dict[str, Any]:
        if not self.is_loaded or self.session is None:
            self.load_model()

        t0 = time.time()
        audio, sr = sf.read(str(audio_path), dtype="float32")
        if audio.ndim > 1:
            audio = np.mean(audio, axis=1)
        duration = len(audio) / float(sr)

        # Process in 25s chunks so CPU RAM stays tiny
        chunk_samples = int(25.0 * sr)
        inputs_meta = {inp.name: inp for inp in self.session.get_inputs()}
        input_names = [inp.name for inp in self.session.get_inputs()]

        text_parts: List[str] = []
        srt_lines: List[str] = []
        vtt_lines: List[str] = ["WEBVTT", ""]

        seg_idx = 1
        for start in range(0, max(len(audio), 1), chunk_samples):
            chunk = audio[start : start + chunk_samples]
            if len(chunk) < int(0.1 * sr):
                continue
            feats = self._extract_log_mel(chunk, sr=sr)
            feat_len = np.array([feats.shape[-1]], dtype=np.int64)

            feed: Dict[str, Any] = {}
            for name in input_names:
                if "len" in name.lower():
                    feed[name] = feat_len
                else:
                    feed[name] = feats

            outputs = self.session.run(None, feed)
            decoded = self._ctc_decode(outputs[0])
            if decoded:
                text_parts.append(decoded)
                s_sec = start / float(sr)
                e_sec = min((start + len(chunk)) / float(sr), duration)
                srt_lines.append(f"{seg_idx}\n{format_timestamp_srt(s_sec)} --> {format_timestamp_srt(e_sec)}\n{decoded}\n")
                vtt_lines.append(f"{format_timestamp_vtt(s_sec)} --> {format_timestamp_vtt(e_sec)}\n{decoded}\n")
                seg_idx += 1

        full_text = " ".join(text_parts).strip()
        if script_type == "devanagari" and full_text:
            from ...transcription.normalizer import normalize_script
            full_text = normalize_script(full_text, target_script="devanagari", preserve_english=False)

        elapsed = time.time() - t0
        logger.info(f"IndicConformer Hindi transcribed {duration:.2f}s audio in {elapsed:.2f}s.")
        return {
            "text": full_text,
            "srt": "\n".join(srt_lines),
            "vtt": "\n".join(vtt_lines),
            "language": "hi",
            "duration": duration,
            "processing_time": round(elapsed, 2),
            "model_used": "indicconformer_hi_onnx",
        }


indicconformer_service = IndicConformerService.get_instance()
