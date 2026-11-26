import sys
import unittest
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.core.config import MODELS_DIR, STORAGE_DIR, DATABASE_PATH
from app.core.file_manager import file_manager
from app.database.db import init_db, get_db_connection
from app.voice.service import VoiceService
from app.projects.service import ProjectService


class TestStorageSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def test_01_path_traversal_and_protected_roots_rejected(self):
        res_trav = file_manager.safe_delete_file("../../etc/passwd")
        self.assertFalse(res_trav["deleted"])
        self.assertIn("traversal", res_trav["reason"].lower())

        res_model = file_manager.safe_delete_file(MODELS_DIR / "kokoro" / "kokoro-v1.0.onnx")
        self.assertFalse(res_model["deleted"])
        self.assertIn("model", res_model["reason"].lower())

        res_db = file_manager.safe_delete_file(DATABASE_PATH)
        self.assertFalse(res_db["deleted"])
        self.assertIn("database", res_db["reason"].lower())

    def test_02_verified_physical_deletion_and_registration(self):
        tmp = STORAGE_DIR / "cache" / f"test_safe_del_{uuid.uuid4().hex[:8]}.wav"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(b"RIFFtest1234")
        fid = file_manager.register_file(tmp, owner_type="tts", owner_id="tts_test_1", category="preview")
        self.assertIsNotNone(fid)

        res = file_manager.safe_delete_file(tmp, ignore_owner_type="tts", ignore_owner_id="tts_test_1")
        self.assertTrue(res["deleted"])
        self.assertTrue(res["verified_removed"])
        self.assertFalse(tmp.exists())

    def test_03_shared_reference_protection(self):
        shared = STORAGE_DIR / "cache" / f"test_shared_{uuid.uuid4().hex[:8]}.wav"
        shared.parent.mkdir(parents=True, exist_ok=True)
        shared.write_bytes(b"shared_audio")
        tr_id = f"tr_test_{uuid.uuid4().hex[:8]}"
        try:
            with get_db_connection() as conn:
                conn.execute(
                    "INSERT INTO transcriptions (id, audio_path, language, text, duration, created_at) VALUES (?, ?, 'hi', 'test', 1.0, '2026-01-01');",
                    (tr_id, str(shared)),
                )
                conn.commit()
            res = file_manager.safe_delete_file(shared, ignore_owner_type="voice", ignore_owner_id="v_other")
            self.assertFalse(res["deleted"])
            self.assertIn("Shared", res["reason"])
            self.assertTrue(shared.exists())
        finally:
            with get_db_connection() as conn:
                conn.execute("DELETE FROM transcriptions WHERE id = ?;", (tr_id,))
                conn.commit()
            if shared.exists():
                shared.unlink()

    def test_04_active_job_protection(self):
        locked = STORAGE_DIR / "cache" / f"test_locked_{uuid.uuid4().hex[:8]}.wav"
        locked.parent.mkdir(parents=True, exist_ok=True)
        locked.write_bytes(b"active_job_audio")
        job_id = f"job_test_{uuid.uuid4().hex[:8]}"
        try:
            with get_db_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO jobs (id, job_type, input_file_paths, status, start_timestamp, last_update_timestamp)
                    VALUES (?, 'tts', ?, 'running', '2026-01-01', '2026-01-01');
                    """,
                    (job_id, f'["{locked}"]'),
                )
                conn.commit()
            res = file_manager.safe_delete_file(locked)
            self.assertFalse(res["deleted"])
            self.assertIn("active job", res["reason"].lower())
            self.assertTrue(locked.exists())
        finally:
            with get_db_connection() as conn:
                conn.execute("DELETE FROM jobs WHERE id = ?;", (job_id,))
                conn.commit()
            if locked.exists():
                locked.unlink()

    def test_05_storage_integrity_checker(self):
        report = file_manager.check_storage_integrity()
        self.assertTrue(report["models_root_protected"])
        self.assertGreaterEqual(report["db_referenced_count"], 1)


if __name__ == "__main__":
    unittest.main()
