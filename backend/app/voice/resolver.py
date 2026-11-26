"""
Shared Voice Resolution Mechanism for Local Voice Studio.
Used consistently across:
- Main Text-to-Speech (routes_tts.py / TTSView)
- Voice Creator Testing (routes_voices.py / verify-test)
- Voice Preview (routes_voices.py / test-voice)
- Documentary Project TTS (documentary/service.py)
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..audio.audio_utils import ensure_wav_path
from ..engines.kokoro.service import BUILTIN_VOICES
from ..engines.piper.service import PIPER_HINDI_VOICES
from .service import voice_service

logger = logging.getLogger(__name__)

BUILTIN_VOICE_IDS = {b["id"] for b in BUILTIN_VOICES} | set(PIPER_HINDI_VOICES.keys()) | {
    "hi_doc_male",
    "hi_doc_female",
}


@dataclass
class ResolvedVoice:
    voice_id: str
    is_cloned: bool
    display_name: str
    model_engine: str
    cloned_profile: Optional[Dict[str, Any]] = None
    reference_wav: Optional[str] = None
    se_embedding_path: Optional[str] = None
    xtts_latents_path: Optional[str] = None
    supported_cloning_engines: Optional[List[str]] = None


def resolve_voice_target(voice_id: str) -> ResolvedVoice:
    """
    Single authoritative resolver for any voice_id (cloned or built-in).
    Never silently substitutes a default built-in voice when a cloned voice ID
    is requested or missing its speaker-conditioning artifacts.
    """
    if not voice_id or not str(voice_id).strip():
        raise ValueError("voice_id cannot be empty")

    vid = str(voice_id).strip()

    # 1. Check built-in voices first (unless overridden in DB, which shouldn't happen)
    if vid in BUILTIN_VOICE_IDS or vid.startswith(("af_", "am_", "bf_", "bm_", "mms_")):
        display = vid
        engine = "kokoro_82m"
        for b in BUILTIN_VOICES:
            if b["id"] == vid:
                display = b["name"]
                engine = b.get("model_engine", "kokoro")
                break
        return ResolvedVoice(
            voice_id=vid,
            is_cloned=False,
            display_name=display,
            model_engine=engine,
        )

    # 2. Look up cloned voice profile in SQLite
    profile = voice_service.get_voice(vid)
    if not profile:
        raise ValueError(
            f"Cloned voice profile '{vid}' was not found in the database. "
            "Please select an existing cloned voice or built-in narrator."
        )

    # 3. Validate speaker-conditioning artifacts on disk
    se_path = profile.get("se_embedding_path")
    se_v2_path = str(Path(se_path).parent / "se_v2.pth") if se_path else None
    valid_se = se_v2_path if (se_v2_path and Path(se_v2_path).exists()) else (se_path if (se_path and Path(se_path).exists()) else None)

    raw_ref = profile.get("optimal_slice_path") or profile.get("reference_audio_path")
    valid_ref = None
    if raw_ref and (Path(raw_ref).exists() or Path(raw_ref).with_suffix(".wav").exists()):
        valid_ref = ensure_wav_path(raw_ref)

    xtts_v2 = str(Path(se_path).parent / "xtts_latents_v2.pth") if se_path else None
    xtts_v1 = str(Path(se_path).parent / "xtts_latents.pth") if se_path else None
    valid_xtts = (
        xtts_v2 if (xtts_v2 and Path(xtts_v2).exists())
        else (xtts_v1 if (xtts_v1 and Path(xtts_v1).exists()) else None)
    )

    from ..engines.indicf5.service import indicf5_service
    from ..engines.xtts.service import xtts_service
    from ..engines.openvoice.service import openvoice_service

    supported_engines: List[str] = []
    if indicf5_service.is_available() and valid_ref:
        supported_engines.append("indicf5_native")
    if xtts_service.is_available() and (valid_xtts or valid_ref):
        supported_engines.append("xtts_v2_multilingual")
    if openvoice_service.config_path.exists() and valid_se:
        supported_engines.append("openvoice_v2_multilingual")

    if not supported_engines:
        raise RuntimeError(
            f"Cloned voice '{profile.get('name', vid)}' ({vid}) has no usable speaker-conditioning "
            f"artifacts or compatible cloning engine available (ref={valid_ref}, se={valid_se}). "
            "Cannot synthesize without falling back to an unrelated default voice."
        )

    return ResolvedVoice(
        voice_id=vid,
        is_cloned=True,
        display_name=profile["name"],
        model_engine=profile.get("model_engine") or supported_engines[0],
        cloned_profile=profile,
        reference_wav=valid_ref,
        se_embedding_path=valid_se,
        xtts_latents_path=valid_xtts,
        supported_cloning_engines=supported_engines,
    )
