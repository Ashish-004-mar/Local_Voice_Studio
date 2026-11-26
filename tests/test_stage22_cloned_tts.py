import os
import sys
import unittest
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

from fastapi.testclient import TestClient
from backend.main import app
from backend.app.audio.audio_utils import ensure_wav_path, validate_synthesized_speech
from backend.app.core.config import GENERATED_AUDIO_DIR, STORAGE_DIR
from backend.app.core.file_manager import file_manager
from backend.app.database.db import get_db_connection
from backend.app.engines.indicf5.service import indicf5_service
from backend.app.engines.router import engine_router
from backend.app.jobs.manager import job_manager
from backend.app.voice.resolver import resolve_voice_target

client = TestClient(app)


class TestStage22ClonedVoiceTTS(unittest.TestCase):
    def setUp(self):
        self.created_test_files = []
        self.created_gen_ids = []

    def tearDown(self):
        for f in self.created_test_files:
            p = Path(f)
            if p.exists():
                p.unlink(missing_ok=True)
        if self.created_gen_ids:
            with get_db_connection() as conn:
                for gid in self.created_gen_ids:
                    conn.execute("DELETE FROM generations WHERE id = ?;", (gid,))
                    conn.execute("DELETE FROM managed_files WHERE owner_id = ?;", (gid,))
                conn.commit()

    def test_01_cloned_voice_in_api_list(self):
        res = client.get("/api/voices")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        cloned_ids = [v["id"] for v in data.get("cloned_voices", [])]
        self.assertIn("voice_611036ce25a2", cloned_ids)

    def test_02_shared_voice_resolver_and_distinct_profiles(self):
        ashu = resolve_voice_target("voice_611036ce25a2")
        self.assertTrue(ashu.is_cloned)
        self.assertEqual(ashu.display_name, "Ashu")
        self.assertTrue(Path(ashu.reference_wav).exists())
        self.assertTrue(Path(ashu.se_embedding_path).exists())

        # Built-in voices resolve cleanly without cloning flag
        kokoro_v = resolve_voice_target("af_heart")
        self.assertFalse(kokoro_v.is_cloned)
        piper_v = resolve_voice_target("piper_hi_pratham")
        self.assertFalse(piper_v.is_cloned)

        # Unknown cloned voice ID must raise ValueError (no silent fallback)
        with self.assertRaises(ValueError):
            resolve_voice_target("voice_does_not_exist_999")

    def test_03_unsupported_engine_explicit_error(self):
        with self.assertRaises(ValueError) as ctx:
            engine_router.synthesize_speech(
                text="नमस्ते यह एक परीक्षण है।",
                voice_id="voice_611036ce25a2",
                requested_engine="kokoro",
            )
        self.assertIn("does not support cloned voice conditioning", str(ctx.exception))

        # Also via HTTP /api/tts/generate -> 400
        res = client.post(
            "/api/tts/generate",
            json={
                "text": "नमस्ते परीक्षण",
                "voice_id": "voice_611036ce25a2",
                "requested_engine": "piper",
            },
        )
        self.assertEqual(res.status_code, 400)

    def test_04_indicf5_safe_chunking_prevents_unpunctuated_collapse(self):
        unpunctuated = " ".join(["यह एक बिना विराम चिह्न वाला लंबा हिंदी वाक्य है"] * 30)
        chunks = indicf5_service._safe_chunk_text(unpunctuated, max_chars=95)
        self.assertGreater(len(chunks), 5)
        for c in chunks:
            self.assertLessEqual(len(c), 120)

    def test_05_beep_detector_rejects_tone_and_accepts_speech(self):
        beep_wav = STORAGE_DIR / "generated_audio" / "tests" / "verify_voice_611036ce25a2_20ae35.wav"
        if beep_wav.exists():
            ok, reason, metrics = validate_synthesized_speech(beep_wav)
            self.assertFalse(ok, f"Expected beep to be rejected, got ok=True ({metrics})")
            self.assertIn("tone/beep", reason)

        preview_wav = STORAGE_DIR / "voice_profiles" / "voice_611036ce25a2" / "preview.wav"
        ok_p, reason_p, metrics_p = validate_synthesized_speech(preview_wav)
        self.assertTrue(ok_p, f"Expected real speech preview to pass, got {reason_p} ({metrics_p})")

    def test_06_webm_to_wav_conversion_regression(self):
        webm = STORAGE_DIR / "recordings" / "rec_007c6e23356a.webm"
        if webm.exists():
            resolved = ensure_wav_path(webm)
            self.assertTrue(resolved.endswith(".wav"))
            self.assertTrue(Path(resolved).exists())

    def test_07_job_cancellation_deletes_in_progress_file(self):
        job = job_manager.create_job(job_type="tts_generation", name="Cancel Cleanup Test")
        job_id = job["id"]
        tmp_wav = GENERATED_AUDIO_DIR / "tts" / f"cancel_test_{uuid.uuid4().hex[:8]}.wav"
        tmp_wav.parent.mkdir(parents=True, exist_ok=True)
        tmp_wav.write_bytes(b"RIFF0000WAVEfmt ")
        self.assertTrue(tmp_wav.exists())

        job_manager.register_in_progress_artifact(job_id, str(tmp_wav))
        cancelled = job_manager.cancel_job(job_id)
        self.assertTrue(cancelled)
        self.assertFalse(tmp_wav.exists(), "Cancelled job artifact should be physically deleted")

    def test_08_builtin_kokoro_and_piper_work(self):
        out_k = GENERATED_AUDIO_DIR / "tests" / f"reg_kokoro_{uuid.uuid4().hex[:6]}.wav"
        self.created_test_files.append(str(out_k))
        samples, sr, dur, model_k, _ = engine_router.synthesize_speech(
            text="Hello, this is a Kokoro built-in voice test.",
            voice_id="af_heart",
            output_wav_path=out_k,
        )
        self.assertEqual(model_k, "kokoro_82m")
        ok, reason, _ = validate_synthesized_speech(out_k, sr)
        self.assertTrue(ok, reason)

        out_p = GENERATED_AUDIO_DIR / "tests" / f"reg_piper_{uuid.uuid4().hex[:6]}.wav"
        self.created_test_files.append(str(out_p))
        samples_p, sr_p, dur_p, model_p, _ = engine_router.synthesize_speech(
            text="नमस्ते, यह एक पाइपर हिंदी परीक्षण है।",
            voice_id="piper_hi_pratham",
            output_wav_path=out_p,
        )
        self.assertEqual(model_p, "piper_hindi")
        ok_p, reason_p, _ = validate_synthesized_speech(out_p, sr_p)
        self.assertTrue(ok_p, reason_p)

    def test_09_cloned_voice_verify_test_and_main_tts_real_inference(self):
        # A. Voice Creator verify-test endpoint with cloned voice
        res_v = client.post(
            "/api/voices/voice_611036ce25a2/verify-test",
            json={
                "test_text": "नमस्ते, यह मेरी क्लोन आवाज़ का परीक्षण है।",
                "test_type": "custom",
                "speed": 1.0,
            },
        )
        self.assertEqual(res_v.status_code, 200, res_v.text)
        data_v = res_v.json()
        self.assertGreater(data_v["duration"], 0.5)
        self.assertEqual(data_v["voice_name"], "Ashu")
        verify_file = BASE_DIR / data_v["audio_url"].lstrip("/")
        self.created_test_files.append(str(verify_file))
        self.assertTrue(verify_file.exists())
        ok_v, reason_v, _ = validate_synthesized_speech(verify_file)
        self.assertTrue(ok_v, f"Verify-test audio invalid: {reason_v}")

        # B. Main TTS endpoint with the same cloned voice
        res_t = client.post(
            "/api/tts/generate",
            json={
                "text": "अंटार्कटिका की बर्फ के नीचे एक रहस्य छिपा है।",
                "voice_id": "voice_611036ce25a2",
                "speed": 1.0,
                "similarity": 0.3,
            },
        )
        self.assertEqual(res_t.status_code, 200, res_t.text)
        data_t = res_t.json()
        self.created_gen_ids.append(data_t["id"])
        self.assertEqual(data_t["voice_name"], "Ashu")
        self.assertIn(data_t["model_used"], ("indicf5_native", "xtts_v2_multilingual", "openvoice_v2_multilingual"))
        tts_file = BASE_DIR / data_t["audio_url"].lstrip("/")
        self.created_test_files.append(str(tts_file))
        self.assertTrue(tts_file.exists())
        ok_t, reason_t, _ = validate_synthesized_speech(tts_file)
        self.assertTrue(ok_t, f"Main TTS cloned audio invalid: {reason_t}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
