"""
Unified Multilingual TTS Engine Router.
Routes text-to-speech synthesis requests to Kokoro, Indic VITS, or OpenVoice V2
based on requested voice, language, accent, and voice-cloning configuration.
"""

import os
import time
import logging
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, Callable
import numpy as np
import soundfile as sf
import torch

from .kokoro.service import kokoro_service
from .indic.service import indic_tts_service
from .openvoice.service import openvoice_service
from .piper.service import PiperService, PIPER_HINDI_VOICES, LEGACY_HINDI_TO_PIPER
from .languages import LanguageRegistry, LANGUAGE_REGISTRY
from ..voice.service import voice_service
from ..voice.resolver import resolve_voice_target, ResolvedVoice
from ..audio.audio_utils import validate_synthesized_speech

piper_service = PiperService.get_instance()

logger = logging.getLogger(__name__)

class EngineRouter:
    _instance = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = EngineRouter()
        return cls._instance

    def synthesize_speech(
        self,
        text: str,
        voice_id: str = "af_heart",
        speed: float = 1.0,
        language: Optional[str] = None,
        similarity: float = 0.3,
        pronunciations: Optional[Dict[str, str]] = None,
        output_wav_path: Optional[Path] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
        requested_engine: Optional[str] = None
    ) -> Tuple[np.ndarray, int, float, str, str]:
        """
        Synthesizes speech across all supported languages and engines.
        Uses the single shared `resolve_voice_target()` mechanism for all workflows.
        Returns: (audio_samples, sample_rate, duration_seconds, model_used, voice_display_name)
        """
        text = text.strip()
        if not text:
            sr = 24000
            return np.zeros(sr // 5, dtype=np.float32), sr, 0.2, "none", voice_id

        # 1. Shared authoritative voice resolution (never silently substitutes a default voice)
        resolved = resolve_voice_target(voice_id)
        if resolved.is_cloned and resolved.cloned_profile:
            if requested_engine and requested_engine in ("kokoro", "kokoro_82m", "piper", "piper_hindi", "indic_tts"):
                raise ValueError(
                    f"Engine '{requested_engine}' does not support cloned voice conditioning for "
                    f"'{resolved.display_name}'. Supported cloning engines: {', '.join(resolved.supported_cloning_engines or [])}."
                )
            return self._synthesize_cloned_voice(
                text=text,
                cloned_voice=resolved.cloned_profile,
                resolved=resolved,
                speed=speed,
                similarity=similarity,
                pronunciations=pronunciations,
                output_wav_path=output_wav_path,
                progress_callback=progress_callback,
                cancel_check=cancel_check
            )

        from ..transcription.normalizer import is_hinglish_or_hindi_text

        # 2. Check if voice_id is an Indian English built-in voice
        indian_en_map = {
            "in_arjun": ("hm_omega", "piper_hi_pratham", "Arjun (Indian English Male - Presenter)"),
            "in_dev": ("hm_psi", "piper_hi_rohan", "Dev (Indian English Male - Deep Documentary)"),
            "in_neha": ("hf_alpha", "piper_hi_priyamvada", "Neha (Indian English Female - Studio Host)"),
            "in_pooja": ("hf_beta", "piper_hi_priyamvada", "Pooja (Indian English Female - Calm Narrator)")
        }
        if voice_id in indian_en_map:
            k_voice, p_voice, display_name = indian_en_map[voice_id]
            if is_hinglish_or_hindi_text(text) and piper_service.is_available():
                samples, sr, dur = piper_service.synthesize(
                    text,
                    voice=p_voice,
                    speed=speed,
                    output_wav_path=str(output_wav_path) if output_wav_path else None,
                    progress_callback=progress_callback,
                    cancel_check=cancel_check
                )
                return samples, sr, dur, "piper_hindi", display_name
            target_lang = "hi" if is_hinglish_or_hindi_text(text) else "en-us"
            samples, sr, dur = kokoro_service.synthesize(
                text,
                voice=k_voice,
                speed=speed,
                lang=target_lang,
                pronunciations=pronunciations,
                progress_callback=progress_callback,
                cancel_check=cancel_check
            )
            if output_wav_path:
                sf.write(str(output_wav_path), samples, sr)
            return samples, sr, dur, "kokoro_multilingual", display_name

        # 3. Check if voice_id is a Hindi built-in voice -> route to fast, zero-totla Piper ONNX
        hindi_kokoro_map = {
            "hm_omega": ("hm_omega", "Kabir (Hindi Male - Deep Documentary)"),
            "hm_psi": ("hm_psi", "Rohan Classic (Hindi Male - Conversational)"),
            "hf_alpha": ("hf_alpha", "Priya (Hindi Female - Clear Documentary)"),
            "hf_beta": ("hf_beta", "Ananya (Hindi Female - Warm Storyteller)"),
            "hi_doc_male": ("hm_omega", "Kabir (Hindi Male - Deep Documentary)"),
            "hi_doc_female": ("hf_alpha", "Priya (Hindi Female - Clear Documentary)"),
        }
        if voice_id in PIPER_HINDI_VOICES or voice_id in hindi_kokoro_map:
            if voice_id in PIPER_HINDI_VOICES:
                display_name = PIPER_HINDI_VOICES[voice_id]["name"]
                k_fallback = "hf_alpha" if PIPER_HINDI_VOICES[voice_id]["gender"] == "female" else "hm_omega"
            else:
                k_fallback, display_name = hindi_kokoro_map[voice_id]

            # Pure English text given to a Hindi voice -> Kokoro English; Hindi/Hinglish -> fast Piper ONNX
            if piper_service.is_available() and (is_hinglish_or_hindi_text(text) or language == "hi"):
                samples, sr, dur = piper_service.synthesize(
                    text,
                    voice=voice_id,
                    speed=speed,
                    output_wav_path=str(output_wav_path) if output_wav_path else None,
                    progress_callback=progress_callback,
                    cancel_check=cancel_check
                )
                return samples, sr, dur, "piper_hindi", display_name

            samples, sr, dur = kokoro_service.synthesize(
                text,
                voice=k_fallback,
                speed=speed,
                lang="hi" if is_hinglish_or_hindi_text(text) else "en-us",
                pronunciations=pronunciations,
                progress_callback=progress_callback,
                cancel_check=cancel_check
            )
            if output_wav_path:
                sf.write(str(output_wav_path), samples, sr)
            return samples, sr, dur, "kokoro_hindi", display_name

        # 4. Check if voice_id is an Indic MMS native voice (e.g. mms_hi_doc, mms_bn_doc, etc.)
        if voice_id.startswith("mms_"):
            lang_code = voice_id.split("_")[1] if len(voice_id.split("_")) > 1 else "hi"
            samples, sr, dur = indic_tts_service.synthesize(
                text,
                lang_code=lang_code,
                speed=speed
            )
            if output_wav_path:
                sf.write(str(output_wav_path), samples, sr)
            lang_info = LANGUAGE_REGISTRY.get(lang_code, {})
            display_name = f"{lang_info.get('name', 'Indic')} Native Narrator"
            return samples, sr, dur, f"mms_tts_{lang_code}", display_name

        # 5. Check if text is Devanagari or explicitly Hindi language
        import re
        has_devanagari = bool(re.search(r'[\u0900-\u097F]', text))
        if has_devanagari or language == "hi":
            is_req_male = voice_id.startswith(("am_", "bm_", "hm_", "in_arjun", "in_dev", "piper_hi_pratham", "piper_hi_rohan"))
            if piper_service.is_available():
                p_voice = "piper_hi_pratham" if is_req_male else "piper_hi_priyamvada"
                dname = PIPER_HINDI_VOICES[p_voice]["name"]
                samples, sr, dur = piper_service.synthesize(
                    text,
                    voice=p_voice,
                    speed=speed,
                    output_wav_path=str(output_wav_path) if output_wav_path else None,
                    progress_callback=progress_callback,
                    cancel_check=cancel_check
                )
                return samples, sr, dur, "piper_hindi", dname
            k_voice = "hm_omega" if is_req_male else "hf_alpha"
            dname = "Kabir (Hindi Male)" if is_req_male else "Priya (Hindi Female)"
            samples, sr, dur = kokoro_service.synthesize(
                text,
                voice=k_voice,
                speed=speed,
                lang="hi",
                pronunciations=pronunciations,
                progress_callback=progress_callback,
                cancel_check=cancel_check
            )
            if output_wav_path:
                sf.write(str(output_wav_path), samples, sr)
            return samples, sr, dur, "kokoro_hindi", dname

        # 6. Fallback to standard Kokoro English voice (preserving US vs UK accent)
        voice_name = voice_id if voice_id.startswith(("af_", "am_", "bf_", "bm_")) else "af_heart"
        en_lang = "en-gb" if voice_name.startswith(("bf_", "bm_")) else "en-us"
        samples, sr, dur = kokoro_service.synthesize(
            text,
            voice=voice_name,
            speed=speed,
            lang=en_lang,
            pronunciations=pronunciations,
            progress_callback=progress_callback,
            cancel_check=cancel_check
        )
        if output_wav_path:
            sf.write(str(output_wav_path), samples, sr)
        return samples, sr, dur, "kokoro_82m", voice_name

    def _synthesize_cloned_voice(
        self,
        text: str,
        cloned_voice: Dict[str, Any],
        speed: float = 1.0,
        similarity: float = 0.3,
        pronunciations: Optional[Dict[str, str]] = None,
        output_wav_path: Optional[Path] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
        resolved: Optional[ResolvedVoice] = None,
    ) -> Tuple[np.ndarray, int, float, str, str]:
        """
        Synthesizes high-fidelity cloned voice speech using a 2-stage neural pipeline:
        Stage 1: Coqui XTTS-v2 (with multi-slice uncompressed conditioning latents) for authentic speech cadence.
        Stage 2: OpenVoice V2 Tone-Color Refinement (in 20s pause-aligned chunks) + Pedalboard Mastering
                 for crisp vocal tract resonance and 93-95%+ speaker timbre match.
        Fallback: Kokoro / Indic base + OpenVoice V2 Tone-Color Transfer.
        """
        import uuid
        from ..core.config import GENERATED_AUDIO_DIR
        from ..transcription.normalizer import is_hinglish_or_hindi_text, normalize_script
        from .xtts.service import xtts_service, master_output_audio

        if pronunciations:
            text = kokoro_service.apply_pronunciations(text, pronunciations)

        voice_display_name = cloned_voice["name"]
        ref_lang = cloned_voice.get("reference_language") or cloned_voice.get("language") or "hi"
        se_path = Path(resolved.se_embedding_path) if (resolved and resolved.se_embedding_path) else Path(cloned_voice["se_embedding_path"])
        ref_slice = (resolved.reference_wav if (resolved and resolved.reference_wav) else None) or cloned_voice.get("optimal_slice_path") or cloned_voice.get("reference_audio_path")

        temp_dir = GENERATED_AUDIO_DIR / "cache"
        temp_dir.mkdir(parents=True, exist_ok=True)
        if output_wav_path is None:
            output_wav_path = temp_dir / f"cloned_{uuid.uuid4().hex[:8]}.wav"

        is_hindi_text = is_hinglish_or_hindi_text(text)
        target_lang = "hi" if is_hindi_text else ("en" if ref_lang.startswith(("hi", "en")) else ref_lang)

        # Primary Sarvam-level Indian Voice Cloning Path: AI4Bharat IndicF5 (native Indian zero-shot)
        from .indicf5.service import indicf5_service
        indicf5_langs = ("hi", "en", "bn", "mr", "ta", "te", "gu", "pa", "kn", "ml", "or", "as")
        if target_lang in indicf5_langs and indicf5_service.is_available() and ref_slice and Path(ref_slice).exists():
            try:
                if progress_callback:
                    progress_callback(2, 100, "Loading IndicF5 native voice cloner...")
                # If using the full reference audio, pass its transcript; if using a sub-slice, let IndicF5 align it cleanly
                raw_ref_path = cloned_voice.get("reference_audio_path")
                ref_transcript = cloned_voice.get("reference_transcript") if (not raw_ref_path or str(ref_slice) == str(raw_ref_path)) else None
                samples, sr, dur = indicf5_service.synthesize(
                    text=text,
                    speaker_wav=str(ref_slice),
                    ref_text=ref_transcript,
                    language=target_lang,
                    speed=speed,
                    nfe_step=10,
                    output_wav_path=str(output_wav_path),
                    apply_mastering=True,
                    progress_callback=progress_callback,
                    cancel_check=cancel_check,
                )
                is_ok, reason, _ = validate_synthesized_speech(samples, sr)
                if not is_ok:
                    raise RuntimeError(f"IndicF5 output validation failed: {reason}")
                return samples, sr, dur, "indicf5_native", voice_display_name
            except InterruptedError:
                raise
            except Exception as f5_err:
                logger.warning(f"IndicF5 cloning failed, falling back to XTTS-v2: {f5_err}", exc_info=True)

        # Secondary 2-Stage High-Fidelity Path: XTTS-v2 Multi-Slice -> OpenVoice Tone-Color Refinement
        if target_lang in ("hi", "en") and xtts_service.is_available() and ref_slice and Path(ref_slice).exists():
            temp_xtts_wav = temp_dir / f"xtts_stage1_{uuid.uuid4().hex[:8]}.wav"
            try:
                if progress_callback:
                    progress_callback(1, 100, "Preparing multi-slice speaker latents...")

                target_se_path, target_xtts_path, ref_slices = voice_service.ensure_v2_conditioning(cloned_voice)
                ref_for_latents = ref_slices if ref_slices else ref_slice

                synth_text = text
                if target_lang == "hi":
                    # Convert Romanized Hindi, numbers/codes & English loanwords cleanly into phonetic Devanagari
                    synth_text = normalize_script(text, target_script="devanagari", preserve_english=False)

                use_refine = (similarity is None or float(similarity) > 0.05) and openvoice_service.config_path.exists()

                def _stage1_cb(done_chunks: int, tot_chunks: int, stage_msg: str):
                    if progress_callback:
                        max_pct = 82 if use_refine else 96
                        pct = int(5 + (done_chunks / max(tot_chunks, 1)) * max_pct)
                        progress_callback(pct, 100, stage_msg)

                samples, sr, dur = xtts_service.synthesize(
                    text=synth_text,
                    language=target_lang,
                    speaker_wav=ref_for_latents,
                    latents_path=target_xtts_path,
                    speed=speed,
                    temperature=0.52,
                    output_wav_path=temp_xtts_wav if use_refine else output_wav_path,
                    apply_mastering=not use_refine,
                    progress_callback=_stage1_cb,
                    cancel_check=cancel_check
                )

                if use_refine:
                    sim_clamped = max(0.0, min(1.0, float(similarity if similarity is not None else 0.3)))
                    tau_val = round(0.18 + sim_clamped * 0.22, 3)

                    def _stage2_cb(done_ov: int, tot_ov: int, stage_msg: str):
                        if progress_callback:
                            pct = int(85 + (done_ov / max(tot_ov, 1)) * 13)
                            progress_callback(pct, 100, stage_msg)

                    try:
                        out_p, dur = openvoice_service.clone_voice(
                            base_audio_path=temp_xtts_wav,
                            target_se=target_se_path,
                            output_audio_path=output_wav_path,
                            tau=tau_val,
                            progress_callback=_stage2_cb,
                            cancel_check=cancel_check
                        )
                        samples, sr = sf.read(str(out_p), dtype="float32")
                    except InterruptedError:
                        raise
                    except Exception as ov_err:
                        logger.warning(f"Stage-2 OpenVoice refinement skipped, saving mastered XTTS audio: {ov_err}")
                        mastered = master_output_audio(samples, sr)
                        sf.write(str(output_wav_path), mastered, sr)
                        samples = mastered
                        dur = len(samples) / sr

                return samples, sr, dur, "xtts_v2_multilingual", voice_display_name
            except InterruptedError:
                raise
            except Exception as e:
                logger.warning(f"XTTS-v2 synthesis failed, falling back to Kokoro+OpenVoice: {e}", exc_info=True)
            finally:
                if temp_xtts_wav.exists():
                    try:
                        temp_xtts_wav.unlink()
                    except Exception:
                        pass

        # Fallback / Regional Indic Path: Clean Language-Matched Base + OpenVoice V2
        if progress_callback:
            progress_callback(15, 100, "Generating base speech & transferring cloned voice...")

        target_se_path = se_path.parent / "se_v2.pth"
        if not target_se_path.exists():
            target_se_path = se_path

        temp_base_wav = temp_dir / f"temp_base_{uuid.uuid4().hex[:8]}.wav"

        desc_and_tags = (cloned_voice.get("description", "") + " " + str(cloned_voice.get("tags", ""))).lower()
        is_male = "female" not in desc_and_tags and ("male" in desc_and_tags or "man" in desc_and_tags)
        if not is_male and "female" not in desc_and_tags:
            is_male = True

        if is_hindi_text:
            base_voice = "hm_omega" if is_male else "hf_alpha"
            samples, sr, _ = kokoro_service.synthesize(
                text,
                voice=base_voice,
                speed=speed,
                lang="hi",
                pronunciations=pronunciations
            )
            sf.write(str(temp_base_wav), samples, sr)
        elif ref_lang in ("bn", "mr", "ta", "te", "gu", "pa", "kn", "ml", "or", "as"):
            samples, sr, _ = indic_tts_service.synthesize(
                text,
                lang_code=ref_lang,
                speed=speed
            )
            sf.write(str(temp_base_wav), samples, sr)
        elif ref_lang in ("hi", "en-in"):
            base_voice = "hm_omega" if is_male else "hf_alpha"
            samples, sr, _ = kokoro_service.synthesize(
                text,
                voice=base_voice,
                speed=speed,
                lang="en-us",
                pronunciations=pronunciations
            )
            sf.write(str(temp_base_wav), samples, sr)
        else:
            base_voice = "am_adam" if is_male else "af_heart"
            samples, sr, _ = kokoro_service.synthesize(
                text,
                voice=base_voice,
                speed=speed,
                lang="en-us",
                pronunciations=pronunciations
            )
            sf.write(str(temp_base_wav), samples, sr)

        try:
            def _fallback_ov_cb(done_ov: int, tot_ov: int, msg: str):
                if progress_callback:
                    pct = int(50 + (done_ov / max(tot_ov, 1)) * 46)
                    progress_callback(pct, 100, msg)

            out_path, dur = openvoice_service.clone_voice(
                base_audio_path=temp_base_wav,
                target_se=target_se_path,
                output_audio_path=output_wav_path,
                tau=0.25,
                progress_callback=_fallback_ov_cb,
                cancel_check=cancel_check
            )
        finally:
            if temp_base_wav.exists():
                temp_base_wav.unlink()

        final_samples, final_sr = sf.read(str(out_path), dtype="float32")
        return final_samples, final_sr, dur, "openvoice_v2_multilingual", voice_display_name

engine_router = EngineRouter.get_instance()
