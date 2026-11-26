import logging
import psutil
from typing import Dict, Any
from .kokoro.service import kokoro_service
from .openvoice.service import openvoice_service
from .whisper.service import whisper_service
from .xtts.service import xtts_service
from .piper.service import PiperService
from .indicf5.service import indicf5_service
from .indicconformer.service import indicconformer_service
from ..core.config import MODELS_DIR
from ..hardware.detector import hardware_detector

piper_service = PiperService.get_instance()

logger = logging.getLogger(__name__)

class EngineManager:
    @staticmethod
    def get_status() -> Dict[str, Any]:
        hw = hardware_detector.get_hardware_info()
        mem = psutil.virtual_memory()

        return {
            "operating_mode": hw["operating_mode"],
            "ram_percent_used": mem.percent,
            "available_ram_gb": round(mem.available / (1024 ** 3), 2),
            "engines": {
                "kokoro": {
                    "name": "Kokoro 82M Fast CPU Engine",
                    "installed": kokoro_service.model_path.exists() and kokoro_service.voices_path.exists(),
                    "loaded": kokoro_service.is_loaded,
                    "type": "tts",
                    "voices_count": len(kokoro_service.get_available_voices()),
                    "sample_rate": 24000
                },
                "piper": {
                    "name": "Piper Hindi ONNX (Fast Neural TTS)",
                    "installed": piper_service.is_available(),
                    "loaded": piper_service.is_loaded,
                    "type": "tts",
                    "voices_count": 3,
                    "sample_rate": 22050
                },
                "indicf5": {
                    "name": "AI4Bharat IndicF5 Native Indian Voice Cloner",
                    "installed": indicf5_service.is_available(),
                    "loaded": indicf5_service.is_loaded,
                    "type": "voice_cloning",
                    "sample_rate": 24000
                },
                "xtts": {
                    "name": "Coqui XTTS-v2 Zero-Shot Voice Cloner (Hindi + English)",
                    "installed": xtts_service.is_available(),
                    "loaded": xtts_service.is_loaded,
                    "type": "voice_cloning",
                    "sample_rate": 24000
                },
                "openvoice": {
                    "name": "OpenVoice V2 Tone Color Converter",
                    "installed": openvoice_service.config_path.exists() and openvoice_service.checkpoint_path.exists(),
                    "loaded": openvoice_service.is_loaded,
                    "type": "voice_cloning",
                    "sample_rate": 22050
                },
                "whisper": {
                    "name": "Faster Whisper Engine",
                    "installed": True,
                    "loaded": whisper_service.is_loaded,
                    "type": "transcription",
                    "model_size": whisper_service.model_size
                },
                "whisper_small": {
                    "name": "Whisper Small INT8 (Balanced Multilingual ASR)",
                    "installed": (MODELS_DIR / "whisper" / "small" / "model.bin").exists(),
                    "loaded": whisper_service.is_loaded and whisper_service.model_size == "small",
                    "type": "transcription",
                    "model_size": "small"
                },
                "whisper_large_v3_turbo": {
                    "name": "Whisper Large-v3-Turbo INT8 (High-Accuracy ASR)",
                    "installed": (MODELS_DIR / "whisper" / "large-v3-turbo" / "model.bin").exists(),
                    "loaded": whisper_service.is_loaded and whisper_service.model_size == "large-v3-turbo",
                    "type": "transcription",
                    "model_size": "large-v3-turbo"
                },
                "indicconformer_hi": {
                    "name": "AI4Bharat IndicConformer Hindi (ONNX ASR)",
                    "installed": indicconformer_service.is_available(),
                    "loaded": indicconformer_service.is_loaded,
                    "type": "transcription"
                }
            }
        }

    @staticmethod
    def load_engine(name: str):
        hw = hardware_detector.get_hardware_info()
        # In low-memory mode, unload others before loading a heavy model
        if hw["operating_mode"] == "low_memory":
            if name in ("openvoice", "indicf5"):
                kokoro_service.unload_model()
                whisper_service.unload_model()
                xtts_service.unload_model()
            elif name == "whisper":
                openvoice_service.unload_model()
                indicf5_service.unload_model()

        if name == "kokoro":
            kokoro_service.load_model()
        elif name == "piper":
            piper_service.load_model()
        elif name == "indicf5":
            indicf5_service.load_model()
        elif name == "xtts":
            xtts_service.load_model()
        elif name == "openvoice":
            openvoice_service.load_model()
        elif name == "whisper":
            whisper_service.load_model()
        elif name == "whisper_small":
            whisper_service.load_model("small")
        elif name == "whisper_large_v3_turbo":
            whisper_service.load_model("large-v3-turbo")
        elif name == "indicconformer_hi":
            indicconformer_service.load_model()
        else:
            raise ValueError(f"Unknown engine: {name}")

    @staticmethod
    def unload_engine(name: str):
        if name == "kokoro":
            kokoro_service.unload_model()
        elif name == "piper":
            piper_service.unload_model()
        elif name == "indicf5":
            indicf5_service.unload_model()
        elif name == "xtts":
            xtts_service.unload_model()
        elif name == "openvoice":
            openvoice_service.unload_model()
        elif name in ("whisper", "whisper_small", "whisper_large_v3_turbo"):
            whisper_service.unload_model()
        elif name == "indicconformer_hi":
            indicconformer_service.unload_model()
        else:
            raise ValueError(f"Unknown engine: {name}")

engine_manager = EngineManager()
