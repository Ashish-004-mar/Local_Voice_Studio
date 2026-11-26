import hashlib
import logging
import mimetypes
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import BASE_DIR, DATABASE_PATH, MODELS_DIR, STORAGE_DIR
from ..database.db import get_db_connection

logger = logging.getLogger(__name__)


class FileManagerService:
    """
    Centralized, security-hardened file & storage manager for Local Voice Studio.
    Enforces:
    - Canonical path resolution & path-traversal / symlink-escape protection
    - Strict separation & protection of models/ (never deletable by user operations)
    - Active-job lock protection & shared-reference checks before deletion
    - Verified physical removal & recovery reporting
    - Storage integrity auditing
    """

    _instance = None

    @classmethod
    def get_instance(cls) -> "FileManagerService":
        if cls._instance is None:
            cls._instance = FileManagerService()
        return cls._instance

    @staticmethod
    def _is_within(child: Path, parent: Path) -> bool:
        try:
            child.relative_to(parent)
            return True
        except ValueError:
            return False

    def validate_authorized_storage_path(self, raw_path: str | Path) -> Tuple[bool, Optional[Path], str]:
        """
        Resolves raw_path canonically and verifies:
        1. No '..' traversal or symlink/junction escape outside STORAGE_DIR.
        2. Not inside MODELS_DIR.
        3. Not the main SQLite database or its WAL/SHM/backup files.
        """
        if not raw_path:
            return False, None, "Empty path"
        raw_str = str(raw_path)
        if ".." in Path(raw_str).parts:
            return False, None, "Path traversal ('..') rejected"

        p = Path(raw_str)
        if not p.is_absolute():
            p = STORAGE_DIR / p

        # Symlink / junction escape check on existing components
        cur = p
        while cur != cur.parent:
            if cur.exists() and cur.is_symlink():
                return False, None, f"Symlink/junction path rejected: {cur}"
            cur = cur.parent

        resolved = Path(os.path.realpath(str(p)))
        storage_root = Path(os.path.realpath(str(STORAGE_DIR)))
        models_root = Path(os.path.realpath(str(MODELS_DIR)))
        db_resolved = Path(os.path.realpath(str(DATABASE_PATH)))

        if self._is_within(resolved, models_root):
            return False, None, "Protected AI model directory cannot be modified or deleted"

        if not self._is_within(resolved, storage_root):
            return False, None, f"Path outside authorized storage root rejected: {resolved}"

        if resolved == storage_root:
            return False, None, "Cannot delete storage root directory"

        if resolved.name.startswith(db_resolved.name):
            return False, None, "Main SQLite database files are protected"

        return True, resolved, "ok"

    def is_referenced_by_active_job(self, target: Path) -> Optional[str]:
        """Returns active job_id if any running/queued job references target, else None."""
        t_str = str(target)
        t_name = target.name
        with get_db_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, input_file_paths, output_file_paths, result_json
                FROM jobs
                WHERE status IN ('queued', 'running', 'processing', 'loading_model', 'preparing');
                """
            ).fetchall()
            for r in rows:
                blob = f"{r['input_file_paths'] or ''} {r['output_file_paths'] or ''} {r['result_json'] or ''}"
                if t_str in blob or (t_name and t_name in blob):
                    return r["id"]
        return None

    def count_external_references(
        self,
        target: Path,
        ignore_owner_type: Optional[str] = None,
        ignore_owner_id: Optional[str] = None,
    ) -> List[str]:
        """
        Checks voices, projects, segments, generations, and transcriptions for active
        references to target (excluding the item currently being deleted).
        """
        t_resolved = str(Path(os.path.realpath(str(target))))
        refs: List[str] = []

        def _matches(val: Optional[str]) -> bool:
            if not val:
                return False
            try:
                return str(Path(os.path.realpath(val))) == t_resolved
            except Exception:
                return val == str(target)

        with get_db_connection() as conn:
            for r in conn.execute("SELECT id, reference_audio_path, preview_audio_path, optimal_slice_path FROM voices;").fetchall():
                if ignore_owner_type == "voice" and r["id"] == ignore_owner_id:
                    continue
                if any(_matches(r[c]) for c in ("reference_audio_path", "preview_audio_path", "optimal_slice_path")):
                    refs.append(f"voice:{r['id']}")

            for r in conn.execute("SELECT id, assembled_audio_path FROM projects;").fetchall():
                if ignore_owner_type == "project" and r["id"] == ignore_owner_id:
                    continue
                if _matches(r["assembled_audio_path"]):
                    refs.append(f"project:{r['id']}")

            for r in conn.execute("SELECT id, project_id, audio_path FROM segments;").fetchall():
                if ignore_owner_type == "project" and r["project_id"] == ignore_owner_id:
                    continue
                if ignore_owner_type == "segment" and r["id"] == ignore_owner_id:
                    continue
                if _matches(r["audio_path"]):
                    refs.append(f"segment:{r['id']}")

            for r in conn.execute("SELECT id, audio_path FROM generations;").fetchall():
                if ignore_owner_type == "tts" and r["id"] == ignore_owner_id:
                    continue
                if _matches(r["audio_path"]):
                    refs.append(f"generation:{r['id']}")

            for r in conn.execute("SELECT id, audio_path FROM transcriptions;").fetchall():
                if ignore_owner_type == "transcription" and r["id"] == ignore_owner_id:
                    continue
                if _matches(r["audio_path"]):
                    refs.append(f"transcription:{r['id']}")

        return refs

    def register_file(
        self,
        file_path: str | Path,
        owner_type: str,
        owner_id: str,
        category: str,
        original_filename: Optional[str] = None,
        job_id: Optional[str] = None,
    ) -> Optional[str]:
        ok, resolved, reason = self.validate_authorized_storage_path(file_path)
        if not ok or resolved is None or not resolved.exists():
            return None

        fid = f"mf_{uuid.uuid4().hex[:12]}"
        rel = resolved.relative_to(Path(os.path.realpath(str(BASE_DIR)))).as_posix()
        mime, _ = mimetypes.guess_type(str(resolved))
        size = resolved.stat().st_size
        now = datetime.now().isoformat()

        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO managed_files (
                    id, owner_type, owner_id, original_filename, stored_filename,
                    relative_path, category, mime_type, size_bytes, job_id, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?);
                """,
                (
                    fid,
                    owner_type,
                    owner_id,
                    original_filename or resolved.name,
                    resolved.name,
                    rel,
                    category,
                    mime or "application/octet-stream",
                    size,
                    job_id,
                    now,
                    now,
                ),
            )
            conn.commit()
        return fid

    def safe_delete_file(
        self,
        raw_path: str | Path,
        ignore_owner_type: Optional[str] = None,
        ignore_owner_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        ok, resolved, reason = self.validate_authorized_storage_path(raw_path)
        if not ok or resolved is None:
            return {"deleted": False, "verified_removed": False, "bytes_recovered": 0, "reason": reason}

        active_job = self.is_referenced_by_active_job(resolved)
        if active_job:
            return {"deleted": False, "verified_removed": False, "bytes_recovered": 0, "reason": f"Locked by active job {active_job}"}

        ext_refs = self.count_external_references(resolved, ignore_owner_type=ignore_owner_type, ignore_owner_id=ignore_owner_id)
        if ext_refs:
            return {"deleted": False, "verified_removed": False, "bytes_recovered": 0, "reason": f"Shared resource referenced by {ext_refs[:3]}"}

        if not resolved.exists():
            return {"deleted": True, "verified_removed": True, "bytes_recovered": 0, "reason": "Already absent"}

        if resolved.is_dir():
            return self.safe_delete_dir(resolved, ignore_owner_type=ignore_owner_type, ignore_owner_id=ignore_owner_id)

        size = resolved.stat().st_size
        try:
            resolved.unlink()
        except Exception as e:
            logger.error(f"Failed to delete file {resolved}: {e}")
            return {"deleted": False, "verified_removed": False, "bytes_recovered": 0, "reason": str(e)}

        verified = not resolved.exists()
        if verified:
            rel = resolved.relative_to(Path(os.path.realpath(str(BASE_DIR)))).as_posix()
            with get_db_connection() as conn:
                conn.execute("DELETE FROM managed_files WHERE relative_path = ?;", (rel,))
                conn.commit()
        return {
            "deleted": verified,
            "verified_removed": verified,
            "bytes_recovered": size if verified else 0,
            "reason": "Deleted and verified" if verified else "File still exists after unlink",
        }

    def safe_delete_dir(
        self,
        raw_dir: str | Path,
        ignore_owner_type: Optional[str] = None,
        ignore_owner_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        ok, resolved, reason = self.validate_authorized_storage_path(raw_dir)
        if not ok or resolved is None:
            return {"deleted": False, "verified_removed": False, "bytes_recovered": 0, "reason": reason}

        if not resolved.exists():
            return {"deleted": True, "verified_removed": True, "bytes_recovered": 0, "reason": "Already absent"}

        active_job = self.is_referenced_by_active_job(resolved)
        if active_job:
            return {"deleted": False, "verified_removed": False, "bytes_recovered": 0, "reason": f"Locked by active job {active_job}"}

        files = [f for f in resolved.rglob("*") if f.is_file()]
        for f in files:
            ext_refs = self.count_external_references(f, ignore_owner_type=ignore_owner_type, ignore_owner_id=ignore_owner_id)
            if ext_refs:
                return {"deleted": False, "verified_removed": False, "bytes_recovered": 0, "reason": f"Shared file {f.name} referenced by {ext_refs[:2]}"}

        total_bytes = sum(f.stat().st_size for f in files)
        try:
            shutil.rmtree(resolved)
        except Exception as e:
            logger.error(f"Failed to delete directory {resolved}: {e}")
            return {"deleted": False, "verified_removed": False, "bytes_recovered": 0, "reason": str(e)}

        verified = not resolved.exists()
        if verified:
            rel_prefix = resolved.relative_to(Path(os.path.realpath(str(BASE_DIR)))).as_posix() + "/%"
            with get_db_connection() as conn:
                conn.execute("DELETE FROM managed_files WHERE relative_path LIKE ?;", (rel_prefix,))
                conn.commit()
        return {
            "deleted": verified,
            "verified_removed": verified,
            "bytes_recovered": total_bytes if verified else 0,
            "reason": "Directory deleted and verified" if verified else "Directory still exists",
        }

    def check_storage_integrity(self) -> Dict[str, Any]:
        """Non-destructive audit of DB-to-filesystem synchronization and protected roots."""
        db_refs: Dict[str, str] = {}
        with get_db_connection() as conn:
            for r in conn.execute("SELECT id, reference_audio_path, preview_audio_path, optimal_slice_path FROM voices;").fetchall():
                for c in ("reference_audio_path", "preview_audio_path", "optimal_slice_path"):
                    if r[c]:
                        db_refs[str(Path(r[c]).resolve())] = f"voice:{r['id']}:{c}"
            for r in conn.execute("SELECT id, assembled_audio_path FROM projects;").fetchall():
                if r["assembled_audio_path"]:
                    db_refs[str(Path(r["assembled_audio_path"]).resolve())] = f"project:{r['id']}"
            for r in conn.execute("SELECT id, audio_path FROM segments;").fetchall():
                if r["audio_path"]:
                    db_refs[str(Path(r["audio_path"]).resolve())] = f"segment:{r['id']}"
            for r in conn.execute("SELECT id, audio_path FROM generations;").fetchall():
                if r["audio_path"]:
                    db_refs[str(Path(r["audio_path"]).resolve())] = f"generation:{r['id']}"
            for r in conn.execute("SELECT id, audio_path FROM transcriptions;").fetchall():
                if r["audio_path"]:
                    db_refs[str(Path(r["audio_path"]).resolve())] = f"transcription:{r['id']}"

        missing_from_disk = [
            {"ref": ref, "path": p} for p, ref in db_refs.items() if not Path(p).exists()
        ]

        unreferenced: List[Dict[str, Any]] = []
        for sub in ("voice_profiles", "generated_audio", "recordings", "projects", "exports"):
            root_sub = STORAGE_DIR / sub
            if not root_sub.exists():
                continue
            for f in root_sub.rglob("*"):
                if not f.is_file():
                    continue
                rf = str(f.resolve())
                if rf not in db_refs and not f.name.startswith("indicf5_ref_") and f.parent.name != "v2_slices":
                    unreferenced.append({
                        "path": str(f.relative_to(BASE_DIR).as_posix()),
                        "size_bytes": f.stat().st_size,
                        "classification": "requires_review",
                    })

        return {
            "models_root_protected": MODELS_DIR.exists(),
            "storage_root": str(STORAGE_DIR),
            "db_referenced_count": len(db_refs),
            "missing_from_disk_count": len(missing_from_disk),
            "missing_from_disk": missing_from_disk,
            "unreferenced_count": len(unreferenced),
            "unreferenced_sample": unreferenced[:50],
        }


file_manager = FileManagerService.get_instance()
