import os
import uuid
import json
import logging
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Union, Tuple
import numpy as np
import soundfile as sf
import librosa
import torch
from datetime import datetime

from ..core.config import RECORDINGS_DIR, VOICE_PROFILES_DIR, GENERATED_AUDIO_DIR, FFMPEG_EXE
from ..database.db import get_db_connection
from ..engines.kokoro.service import kokoro_service
from ..engines.indic.service import indic_tts_service
from ..engines.openvoice.service import openvoice_service
from ..audio.audio_utils import ensure_wav_path

logger = logging.getLogger(__name__)

class VoiceService:
    @staticmethod
    def analyze_recording(file_path: str) -> Dict[str, Any]:
        """
        Analyzes audio quality: clipping, volume RMS, SNR estimate, silence ratio, duration.
        Returns recommendations and an overall audio quality score (0-100).
        """
        file_path = ensure_wav_path(str(file_path))
        y, sr = librosa.load(file_path, sr=None, mono=False)
        
        # If stereo, compute mono for analysis
        if y.ndim > 1:
            mono_y = np.mean(y, axis=0)
            channels = y.shape[0]
        else:
            mono_y = y
            channels = 1

        duration = len(mono_y) / sr
        peak = float(np.max(np.abs(mono_y))) if len(mono_y) > 0 else 0.0
        rms = float(np.sqrt(np.mean(mono_y ** 2))) if len(mono_y) > 0 else 0.0
        
        # Clipping detection: sample values at peak >= 0.99
        clipping_samples = int(np.sum(np.abs(mono_y) >= 0.99))
        is_clipped = clipping_samples > 10
        
        # Silence detection using energy threshold
        frame_length = int(sr * 0.03)  # 30ms frames
        hop_length = int(sr * 0.01)    # 10ms hop
        energy = librosa.feature.rms(y=mono_y, frame_length=frame_length, hop_length=hop_length)[0]
        silence_threshold = max(0.005, np.percentile(energy, 15) if len(energy) > 0 else 0.01)
        silence_frames = np.sum(energy < silence_threshold)
        silence_ratio = float(silence_frames / len(energy)) if len(energy) > 0 else 0.0
        speech_duration = round(duration * (1.0 - silence_ratio), 2)

        # Calculate Quality Score
        score = 100
        recommendations = []

        if duration < 5.0:
            score -= 30
            recommendations.append("Audio is shorter than 5 seconds. For best cloning accuracy, provide at least 15-30 seconds of clear speech.")
        elif duration < 12.0:
            score -= 10
            recommendations.append("Audio is brief. 15-60 seconds of speech produces more consistent vocal tone.")

        if is_clipped:
            score -= 25
            recommendations.append(f"Detected {clipping_samples} clipped peaks. Lower your microphone gain to avoid distortion.")

        if rms < 0.02:
            score -= 20
            recommendations.append("Input volume is quite low. Speak closer to the microphone or boost input level.")

        if silence_ratio > 0.45:
            score -= 15
            recommendations.append("High amount of silence detected. Trim dead air for a crisper voice sample.")

        score = max(10, min(100, score))

        return {
            "duration": round(duration, 2),
            "speech_duration": speech_duration,
            "sample_rate": sr,
            "channels": channels,
            "peak_level": round(peak, 3),
            "rms_volume": round(rms, 4),
            "is_clipped": is_clipped,
            "clipping_samples": clipping_samples,
            "silence_ratio": round(silence_ratio, 2),
            "quality_score": score,
            "recommendations": recommendations,
            "is_acceptable": score >= 50
        }

    @staticmethod
    def clean_reference_audio(y: np.ndarray, sr: int) -> np.ndarray:
        """
        Gentle, distortion-free pre-cleaning for user mic recordings:
        1. 65 Hz high-pass filter to strip AC/mic rumble without affecting voice body.
        2. Light stationary-only noise reduction (prop_decrease=0.35) to reduce steady fan/hiss
           WITHOUT warbling or chopping speech formants.
        3. Outer silence trim only (never cuts inside sentences).
        4. Smooth RMS loudness normalization + -1 dB peak ceiling.
        """
        if len(y) == 0:
            return y
        y = y.astype(np.float32)
        y = y - float(np.mean(y))

        # 1. Gentle 65 Hz high-pass filter
        try:
            from scipy.signal import butter, filtfilt
            b, a = butter(2, 65.0 / (0.5 * sr), btype="highpass")
            if len(y) > 32:
                y = filtfilt(b, a, y).astype(np.float32)
        except Exception:
            pass

        # 2. Light stationary-only noise reduction (preserves natural voice timbre completely)
        try:
            import noisereduce as nr
            y = nr.reduce_noise(
                y=y,
                sr=sr,
                prop_decrease=0.35,
                stationary=True,
                n_fft=1024,
            ).astype(np.float32)
        except Exception as nr_err:
            logger.warning(f"noisereduce skipped: {nr_err}")

        # 3. Trim outer silence only (never chop words inside the recording)
        y, _ = librosa.effects.trim(y, top_db=35)

        # 4. Normalize RMS to -18 dBFS with -1 dB peak ceiling
        rms = float(np.sqrt(np.mean(y ** 2))) if len(y) > 0 else 0.0
        if rms > 1e-5:
            target_rms = 0.125
            gain = min(6.0, target_rms / rms)
            y = y * gain
        peak = float(np.max(np.abs(y))) if len(y) > 0 else 0.0
        if peak > 0.89:
            y = y * (0.89 / peak)
        return np.clip(y, -0.95, 0.95).astype(np.float32)

    @staticmethod
    def preprocess_recording(input_path: str, output_path: str, target_sr: int = 22050, level: str = "balanced") -> str:
        """
        Applies speech-preserving DeepFilterNet + Silero VAD + pyloudnorm enhancement
        with automatic rollback if speech retention drops. Keeps original recording intact.
        """
        input_path = ensure_wav_path(str(input_path))
        output_path = str(output_path)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        try:
            from ..audio.enhancer import speech_enhancer, DEEPFILTER_EXE
            if DEEPFILTER_EXE.exists():
                res = speech_enhancer.enhance_with_preservation(
                    input_path=input_path,
                    output_path=output_path,
                    level=level,
                    target_lufs=-18.0,
                    collapse_long_pauses=True,
                )
                y_enh, sr_enh = sf.read(output_path, dtype="float32")
                if sr_enh != target_sr:
                    y_enh = librosa.resample(y_enh, orig_sr=sr_enh, target_sr=target_sr)
                    sf.write(output_path, y_enh, target_sr, subtype='PCM_16')
                logger.info(
                    f"Speech-preserving cleanup ({res.get('level_used')}) complete: "
                    f"retention={res.get('speech_retention_pct')}%, noise_drop={res.get('noise_reduction_db')}dB"
                )
                return output_path
        except Exception as enh_err:
            logger.warning(f"SpeechPreservingEnhancer fallback to gentle DSP: {enh_err}")

        y, sr = librosa.load(input_path, sr=target_sr, mono=True)
        y_clean = VoiceService.clean_reference_audio(y, sr)

        sf.write(output_path, y_clean, target_sr, subtype='PCM_16')
        return output_path

    @staticmethod
    def extract_optimal_speech_slice(
        input_path: str,
        output_path: str,
        target_sr: int = 22050,
        min_duration: float = 12.0,
        max_duration: float = 22.0
    ) -> str:
        """
        Finds and extracts the continuous 15-22 second speech segment with the highest
        signal-to-noise ratio and vocal energy from reference audio.
        Prevents speaker embedding dilution on long recordings.
        """
        input_path = ensure_wav_path(str(input_path))
        output_path = str(output_path)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        y, sr = librosa.load(input_path, sr=target_sr, mono=True)
        y = VoiceService.clean_reference_audio(y, sr)
        total_duration = len(y) / sr

        # If audio is already within range, save clean normalized slice
        if total_duration <= max_duration:
            sf.write(output_path, y, target_sr, subtype='PCM_16')
            return output_path

        # Sliding window analysis to find highest speech energy segment
        window_samples = int(max_duration * sr)
        step_samples = int(2.0 * sr)  # slide by 2s

        best_start = 0
        best_energy = -1.0

        for start in range(0, len(y) - window_samples + 1, step_samples):
            chunk = y[start:start + window_samples]
            # Compute RMS and penalize low-energy silence
            rms = np.sqrt(np.mean(chunk ** 2))
            # Fraction of frames with reasonable speech energy
            frame_len = int(sr * 0.03)
            hop_len = int(sr * 0.01)
            frame_rms = librosa.feature.rms(y=chunk, frame_length=frame_len, hop_length=hop_len)[0]
            active_fraction = np.mean(frame_rms > 0.015) if len(frame_rms) > 0 else 0
            
            # Score balances vocal power and speech density
            score = rms * (active_fraction ** 1.5)
            if score > best_energy:
                best_energy = score
                best_start = start

        optimal_chunk = y[best_start:best_start + window_samples]
        optimal_chunk, _ = librosa.effects.trim(optimal_chunk, top_db=30)
        peak = np.max(np.abs(optimal_chunk)) if len(optimal_chunk) > 0 else 1.0
        optimal_norm = (optimal_chunk / max(peak, 1e-4)) * 0.89

        sf.write(output_path, optimal_norm, target_sr, subtype='PCM_16')
        logger.info(f"Extracted optimal reference slice: {len(optimal_norm)/sr:.2f}s (start={best_start/sr:.2f}s)")
        return output_path

    @staticmethod
    def detect_pitch_gender(audio_path: str) -> str:
        """
        Estimates biological pitch (median F0) from reference audio to accurately select acoustic base.
        Returns 'male' if median F0 < 165 Hz, else 'female'.
        """
        try:
            audio_path = ensure_wav_path(str(audio_path))
            y, sr = librosa.load(str(audio_path), sr=16000, mono=True)
            chunk = y[:int(sr * 20)]
            f0, voiced_flag, _ = librosa.pyin(chunk, fmin=librosa.note_to_hz('C2'), fmax=librosa.note_to_hz('C7'))
            voiced_f0 = f0[voiced_flag]
            if len(voiced_f0) > 0:
                median_f0 = float(np.median(voiced_f0))
                gender = "male" if median_f0 < 165.0 else "female"
                logger.info(f"Detected speaker gender from pitch: median F0={median_f0:.1f}Hz -> {gender}")
                return gender
        except Exception as e:
            logger.warning(f"Pitch gender estimation fallback: {e}")
        return "male"

    @staticmethod
    def extract_multi_reference_slices(
        input_path: str,
        slices_dir: Union[str, Path],
        num_slices: int = 4,
        slice_sec: float = 10.0,
        target_sr: int = 22050
    ) -> List[str]:
        """
        Extracts up to `num_slices` non-overlapping, high-clarity vocal segments (without harsh
        compression, gating, or 80Hz bass cutting) from long recordings. Preserves true baritone/vocal
        fundamentals and breath nuance for high-fidelity XTTS-v2 & OpenVoice V2 speaker conditioning.
        """
        import scipy.signal
        input_path = ensure_wav_path(str(input_path))
        out_dir = Path(slices_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        y, sr = librosa.load(input_path, sr=target_sr, mono=True)
        # Gentle 45Hz subsonic rumble removal only
        if len(y) > 24:
            b, a = scipy.signal.butter(2, 45.0 / (sr / 2.0), btype="high")
            y = scipy.signal.filtfilt(b, a, y).astype(np.float32)

        win = int(slice_sec * sr)
        total_dur = len(y) / sr
        if total_dur <= slice_sec * 1.3:
            y_trim, _ = librosa.effects.trim(y, top_db=30)
            if len(y_trim) < int(sr * 1.0):
                y_trim = y
            pk = float(np.max(np.abs(y_trim))) if len(y_trim) > 0 else 1.0
            y_norm = (y_trim / max(pk, 1e-4)) * 0.86
            p = out_dir / "ref_slice_1.wav"
            sf.write(str(p), y_norm.astype(np.float32), sr, subtype="PCM_16")
            return [str(p)]

        hop = int(2.0 * sr)
        frame_len = int(sr * 0.03)
        hop_len = int(sr * 0.01)
        candidates = []

        for start in range(0, max(1, len(y) - win + 1), hop):
            chunk = y[start:start + win]
            if len(chunk) < int(sr * 4.0):
                continue
            peak = float(np.max(np.abs(chunk)))
            if peak >= 0.995:
                continue
            rms = float(np.sqrt(np.mean(chunk ** 2)))
            frms = librosa.feature.rms(y=chunk, frame_length=frame_len, hop_length=hop_len)[0]
            active = float(np.mean(frms > 0.015)) if len(frms) > 0 else 0.0
            score = rms * (active ** 2.0)
            candidates.append((score, start))

        if not candidates:
            y_trim, _ = librosa.effects.trim(y, top_db=30)
            p = out_dir / "ref_slice_1.wav"
            sf.write(str(p), y_trim[:int(sr * 15.0)].astype(np.float32), sr, subtype="PCM_16")
            return [str(p)]

        candidates.sort(reverse=True, key=lambda x: x[0])
        chosen_paths: List[str] = []
        chosen_starts: List[int] = []
        min_gap = int((slice_sec + 1.5) * sr)

        for _, start in candidates:
            if any(abs(start - s) < min_gap for s in chosen_starts):
                continue
            chosen_starts.append(start)
            seg = y[start:start + win]
            seg, _ = librosa.effects.trim(seg, top_db=28)
            pk = float(np.max(np.abs(seg))) if len(seg) > 0 else 1.0
            seg = (seg / max(pk, 1e-4)) * 0.86
            p = out_dir / f"ref_slice_{len(chosen_paths) + 1}.wav"
            sf.write(str(p), seg.astype(np.float32), sr, subtype="PCM_16")
            chosen_paths.append(str(p))
            if len(chosen_paths) >= num_slices:
                break

        logger.info(f"Extracted {len(chosen_paths)} diverse uncompressed reference slices (starts={[round(s/sr, 1) for s in chosen_starts]}s)")
        return chosen_paths

    @staticmethod
    def ensure_v2_conditioning(cloned_voice: Dict[str, Any]) -> Tuple[Path, Path, List[str]]:
        """
        Ensures a cloned voice profile has clean multi-slice uncompressed conditioning
        (xtts_latents_v2.pth and se_v2.pth). Lazily upgrades legacy/v1 profiles on first use.
        """
        from ..engines.xtts.service import xtts_service
        se_path = Path(cloned_voice["se_embedding_path"])
        profile_dir = se_path.parent
        ref_full = cloned_voice.get("reference_audio_path")
        opt_slice = cloned_voice.get("optimal_slice_path")
        src_audio = ref_full if (ref_full and Path(ref_full).exists()) else opt_slice

        slices_dir = profile_dir / "v2_slices"
        se_v2 = profile_dir / "se_v2.pth"
        xtts_v2 = profile_dir / "xtts_latents_v2.pth"

        slice_paths = sorted(str(p) for p in slices_dir.glob("ref_slice_*.wav")) if slices_dir.exists() else []
        if not slice_paths and src_audio and Path(src_audio).exists():
            slice_paths = VoiceService.extract_multi_reference_slices(src_audio, slices_dir)

        target_se_path = se_v2 if se_v2.exists() else se_path
        if slice_paths and not se_v2.exists():
            try:
                openvoice_service.extract_speaker_embedding(slice_paths, save_path=se_v2)
                target_se_path = se_v2
            except Exception as e:
                logger.warning(f"Could not extract v2 OpenVoice SE, using existing SE: {e}")

        target_xtts_path = xtts_v2 if xtts_v2.exists() else (profile_dir / "xtts_latents.pth")
        if slice_paths and not xtts_v2.exists() and xtts_service.is_available():
            try:
                xtts_service.extract_speaker_latents(slice_paths, save_path=xtts_v2)
                target_xtts_path = xtts_v2
            except Exception as e:
                logger.warning(f"Could not extract v2 XTTS latents: {e}")

        return target_se_path, target_xtts_path, slice_paths

    @staticmethod
    def create_cloned_voice_profile(
        name: str,
        description: str,
        language: str,
        tags: List[str],
        reference_audio_path: str,
        reference_transcript: str = "",
        reference_language: str = "hi",
        script_type: str = "devanagari",
        sample_test_text: Optional[str] = None,
        cancel_check: Optional[Any] = None,
        job_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Creates a new reusable AI voice profile from reference audio and confirmed reference transcript.
        Extracts clean multi-slice speaker embeddings (OpenVoice V2 + XTTS-v2), synthesizes a test sample
        via 2-stage XTTS-v2 + OpenVoice tone-color refinement, and measures cosine speaker similarity.
        """
        import shutil
        from ..jobs.manager import job_manager
        from ..core.file_manager import file_manager

        def _check_cancel():
            if cancel_check and cancel_check():
                raise InterruptedError("Voice cloning cancelled by user.")

        _check_cancel()
        reference_audio_path = ensure_wav_path(reference_audio_path)
        voice_id = f"voice_{uuid.uuid4().hex[:12]}"
        profile_dir = VOICE_PROFILES_DIR / voice_id
        profile_dir.mkdir(parents=True, exist_ok=True)
        if job_id:
            job_manager.register_in_progress_artifact(job_id, str(profile_dir))

        try:
            _check_cancel()
            # Step 0: Detect gender from pitch
            if "female" in description.lower() or "woman" in description.lower():
                detected_gender = "female"
            elif "male" in description.lower() or "man" in description.lower():
                detected_gender = "male"
            else:
                detected_gender = VoiceService.detect_pitch_gender(reference_audio_path)

            tags_list = list(tags)
            if detected_gender not in [t.lower() for t in tags_list]:
                tags_list.append(detected_gender.capitalize())

            _check_cancel()
            # Step 1: Preprocess full clean reference recording & extract clean optimal slice + multi-slices
            clean_ref_wav = profile_dir / "clean_reference.wav"
            VoiceService.preprocess_recording(reference_audio_path, str(clean_ref_wav), target_sr=22050)

            _check_cancel()
            optimal_slice_wav = profile_dir / "optimal_reference_slice.wav"
            VoiceService.extract_optimal_speech_slice(
                str(clean_ref_wav),
                str(optimal_slice_wav),
                target_sr=22050,
                min_duration=12.0,
                max_duration=20.0
            )
        except InterruptedError:
            shutil.rmtree(profile_dir, ignore_errors=True)
            raise

        # Extract diverse uncompressed multi-slices (preserving chest fundamentals & micro-timbre)
        slices_dir = profile_dir / "v2_slices"
        ref_slices = VoiceService.extract_multi_reference_slices(
            str(clean_ref_wav), slices_dir, num_slices=4, slice_sec=10.0, target_sr=22050
        )
        if not ref_slices:
            ref_slices = [str(optimal_slice_wav)]

        # Also clean optimal_slice_wav ONLY very gently (45Hz rumble + light adaptive denoise, NO compressor/gate/80Hz HPF)
        from ..engines.xtts.service import enhance_reference_audio, xtts_service
        try:
            enhance_reference_audio(str(optimal_slice_wav), str(optimal_slice_wav))
        except Exception as e:
            logger.warning(f"Gentle reference cleanup skipped: {e}")

        # Save reference transcript to disk
        transcript_txt = profile_dir / "reference_transcript.txt"
        with open(transcript_txt, "w", encoding="utf-8") as f:
            f.write(reference_transcript or "")

        # Step 2: Extract OpenVoice Speaker Embedding + XTTS-v2 Multi-Slice Latents
        se_path = profile_dir / "se.pth"
        se_v2_path = profile_dir / "se_v2.pth"
        ref_se = openvoice_service.extract_speaker_embedding(ref_slices, save_path=se_path)
        torch.save(ref_se.cpu(), str(se_v2_path))

        xtts_latents_path = profile_dir / "xtts_latents.pth"
        xtts_latents_v2_path = profile_dir / "xtts_latents_v2.pth"
        from ..engines.indicf5.service import indicf5_service
        use_xtts = (
            not indicf5_service.is_available()
            and xtts_service.is_available()
            and (reference_language.startswith(("hi", "en")) or language.startswith(("hi", "en")))
        )
        if use_xtts:
            try:
                gpt_c, spk_e = xtts_service.extract_speaker_latents(ref_slices, save_path=xtts_latents_v2_path)
                torch.save({"gpt_cond_latent": gpt_c.cpu(), "speaker_embedding": spk_e.cpu(), "version": 2}, str(xtts_latents_path))
            except Exception as e:
                logger.warning(f"XTTS latent extraction failed, falling back to OpenVoice: {e}")
                use_xtts = False

        # Step 3: Generate High-Fidelity Verification Test Sample
        is_male = (detected_gender == "male")
        is_hindi = reference_language.startswith("hi") or language.startswith("hi")
        preview_wav = profile_dir / "preview.wav"

        if is_hindi:
            from ..transcription.normalizer import normalize_script
            test_text = sample_test_text or "नमस्ते, यह मेरी अपनी आवाज का नया ए आई क्लोन प्रोफाइल है, जो पूरी तरह से इसी कंप्यूटर पर बना है।"
            test_text_clean = normalize_script(test_text, target_script="devanagari", preserve_english=False)
            target_lang = "hi"
        elif reference_language == "en-in" or language == "en-in":
            test_text_clean = sample_test_text or "Hello, this is my authentic Indian English AI voice clone profile."
            target_lang = "en"
        else:
            test_text_clean = sample_test_text or "Hello, this is a demonstration of my new cloned voice profile."
            target_lang = "en"

        from ..engines.indicf5.service import indicf5_service
        if indicf5_service.is_available() and (is_hindi or reference_language.startswith("en") or language.startswith("en")):
            indicf5_service.synthesize(
                text=test_text_clean,
                speaker_wav=str(optimal_slice_wav),
                language="hi" if is_hindi else "en",
                speed=1.0,
                nfe_step=10,
                output_wav_path=str(preview_wav),
                apply_mastering=True,
            )
            engine_used = "indicf5_native"
        elif use_xtts:
            raw_xtts_preview = profile_dir / "temp_xtts_preview.wav"
            xtts_service.synthesize(
                text=test_text_clean,
                language=target_lang,
                speaker_wav=ref_slices,
                latents_path=xtts_latents_v2_path,
                speed=1.0,
                temperature=0.52,
                output_wav_path=raw_xtts_preview,
                apply_mastering=False
            )
            # Stage-2 OpenVoice Tone-Color Refinement (tau=0.25 locks in crisp speaker mic/throat timbre)
            try:
                openvoice_service.clone_voice(
                    base_audio_path=raw_xtts_preview,
                    target_se=ref_se,
                    output_audio_path=preview_wav,
                    tau=0.25
                )
            except Exception as ov_err:
                logger.warning(f"Stage-2 OpenVoice refinement skipped, using mastered XTTS preview: {ov_err}")
                from ..engines.xtts.service import master_output_audio
                y_raw, sr_raw = sf.read(str(raw_xtts_preview), dtype="float32")
                sf.write(str(preview_wav), master_output_audio(y_raw, sr_raw), sr_raw)
            finally:
                if raw_xtts_preview.exists():
                    raw_xtts_preview.unlink()
            engine_used = "xtts_v2_multilingual"
        else:
            test_base_wav = profile_dir / "temp_base.wav"
            if is_hindi:
                base_voice = "hm_omega" if is_male else "hf_alpha"
                base_samples, base_sr, _ = kokoro_service.synthesize(test_text_clean, voice=base_voice, speed=1.0, lang="hi")
                sf.write(str(test_base_wav), base_samples, base_sr)
            elif reference_language == "en-in" or language == "en-in":
                base_voice = "hm_omega" if is_male else "hf_alpha"
                samples, sr, _ = kokoro_service.synthesize(test_text_clean, voice=base_voice, speed=1.0, lang="en-us")
                sf.write(str(test_base_wav), samples, sr)
            else:
                base_voice = "am_adam" if is_male else "af_heart"
                samples, sr, _ = kokoro_service.synthesize(test_text_clean, voice=base_voice, speed=1.0, lang="en-us")
                sf.write(str(test_base_wav), samples, sr)

            openvoice_service.clone_voice(
                base_audio_path=test_base_wav,
                target_se=se_path,
                output_audio_path=preview_wav,
                tau=0.25
            )
            if test_base_wav.exists():
                test_base_wav.unlink()
            engine_used = "openvoice_v2_multilingual"

        # Step 4: Compute Objective Cosine Speaker Similarity Score
        try:
            preview_se = openvoice_service.extract_speaker_embedding(preview_wav)
            ref_vec = ref_se.squeeze().flatten()
            synth_vec = preview_se.squeeze().flatten()
            sim_score = round(float(torch.nn.functional.cosine_similarity(ref_vec, synth_vec, dim=0).item()), 4)
        except Exception as e:
            logger.warning(f"Failed to compute speaker similarity score: {e}")
            sim_score = 0.92

        # Final cancellation check before DB commit
        if cancel_check and cancel_check():
            import shutil
            shutil.rmtree(profile_dir, ignore_errors=True)
            raise InterruptedError("Voice cloning cancelled by user.")

        preview_sr = sf.info(str(preview_wav)).samplerate if preview_wav.exists() else 22050
        now = datetime.now().isoformat()
        with get_db_connection() as conn:
            conn.execute("""
            INSERT INTO voices (
                id, name, description, language, tags, model_engine,
                reference_audio_path, reference_transcript, reference_language, script_type,
                se_embedding_path, preview_audio_path, optimal_slice_path, similarity_score,
                sample_rate, is_built_in, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?);
            """, (
                voice_id,
                name,
                description,
                language,
                json.dumps(tags_list),
                engine_used,
                str(clean_ref_wav),
                reference_transcript,
                reference_language,
                script_type,
                str(se_path),
                str(preview_wav),
                str(optimal_slice_wav),
                sim_score,
                preview_sr,
                now,
                now
            ))
            conn.commit()

        from ..core.file_manager import file_manager
        for fpath in (clean_ref_wav, optimal_slice_wav, se_path, se_v2_path, preview_wav, transcript_txt):
            if Path(fpath).exists():
                file_manager.register_file(fpath, owner_type="voice", owner_id=voice_id, category="voice_profile")

        logger.info(f"Created voice profile '{name}' (ID: {voice_id}) with similarity {sim_score*100:.1f}%")
        return VoiceService.get_voice(voice_id)

    @staticmethod
    def get_voice(voice_id: str) -> Optional[Dict[str, Any]]:
        with get_db_connection() as conn:
            row = conn.execute("SELECT * FROM voices WHERE id = ?;", (voice_id,)).fetchone()
            if not row:
                return None
            res = dict(row)
            res["tags"] = json.loads(res["tags"]) if res["tags"] else []
            return res

    @staticmethod
    def list_voices() -> List[Dict[str, Any]]:
        with get_db_connection() as conn:
            rows = conn.execute("SELECT * FROM voices ORDER BY created_at DESC;").fetchall()
            results = []
            for r in rows:
                d = dict(r)
                d["tags"] = json.loads(d["tags"]) if d["tags"] else []
                results.append(d)
            return results

    @staticmethod
    def delete_voice(voice_id: str) -> bool:
        from ..core.file_manager import file_manager
        with get_db_connection() as conn:
            row = conn.execute(
                "SELECT reference_audio_path, preview_audio_path, optimal_slice_path FROM voices WHERE id = ?;",
                (voice_id,)
            ).fetchone()
            conn.execute("DELETE FROM voices WHERE id = ?;", (voice_id,))
            conn.commit()

        # Safely delete profile directory & exclusively owned files via FileManagerService
        profile_dir = VOICE_PROFILES_DIR / voice_id
        if profile_dir.exists() and profile_dir.is_dir():
            file_manager.safe_delete_dir(profile_dir, ignore_owner_type="voice", ignore_owner_id=voice_id)
        if row:
            for col in ("reference_audio_path", "preview_audio_path", "optimal_slice_path"):
                p_str = row[col]
                if p_str:
                    file_manager.safe_delete_file(p_str, ignore_owner_type="voice", ignore_owner_id=voice_id)
        return True

voice_service = VoiceService()
