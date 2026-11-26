"""
Persistent Background Job Manager and Worker Engine.
Backed by SQLite for full persistence across tab switches, route changes,
browser window reloads, and background execution.
"""

import threading
import queue
import time
import uuid
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional, Callable, List
from pathlib import Path

from ..database.db import get_db_connection

logger = logging.getLogger("local_voice_studio.jobs")

class PersistentJobManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(PersistentJobManager, cls).__new__(cls)
                cls._instance._init_manager()
            return cls._instance

    def _init_manager(self):
        self.lock = threading.Lock()
        self.active_threads: Dict[str, threading.Thread] = {}
        self.subscribers: Dict[str, List[queue.Queue]] = {}
        self.in_progress_artifacts: Dict[str, List[str]] = {}
        # Model execution lock to prevent parallel heavy inference CPU thrashing
        self.inference_lock = threading.Lock()

    def register_in_progress_artifact(self, job_id: Optional[str], path: str):
        """Tracks a file or directory currently being created by a job so cancellation cleans it up."""
        if not job_id or not path:
            return
        with self.lock:
            lst = self.in_progress_artifacts.setdefault(job_id, [])
            if str(path) not in lst:
                lst.append(str(path))

    def cleanup_in_progress_artifacts(self, job_id: Optional[str]) -> int:
        """Safely deletes any partial files/directories created by a cancelled job."""
        if not job_id:
            return 0
        with self.lock:
            paths = self.in_progress_artifacts.pop(job_id, [])
        if not paths:
            return 0

        import shutil
        from ..core.file_manager import file_manager
        removed = 0
        for p_str in paths:
            try:
                ok, resolved, _ = file_manager.validate_authorized_storage_path(p_str)
                if not ok or not resolved or not resolved.exists():
                    continue
                if resolved.is_dir():
                    shutil.rmtree(resolved, ignore_errors=True)
                    if not resolved.exists():
                        removed += 1
                elif resolved.is_file():
                    resolved.unlink(missing_ok=True)
                    if not resolved.exists():
                        removed += 1
            except Exception as e:
                logger.warning(f"Failed to clean up cancelled artifact '{p_str}': {e}")
        if removed:
            logger.info(f"Cleaned up {removed} partial artifact(s) for cancelled job {job_id}")
        return removed

    def create_job(
        self,
        job_type: str = "generic_task",
        name: str = "",
        project_id: Optional[str] = None,
        voice_profile_id: Optional[str] = None,
        selected_model: Optional[str] = None,
        input_file_paths: Optional[List[str]] = None,
        output_file_paths: Optional[List[str]] = None,
        total_segments: int = 1,
        total_steps: Optional[int] = None,
        idempotency_key: Optional[str] = None,
        checkpoint_info: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Creates and persists a job record in SQLite.
        If an active job already exists with the given idempotency_key, returns the existing job.
        Supports both modern and legacy parameter names.
        """
        now = datetime.now().isoformat()
        tot = total_steps if total_steps is not None else total_segments

        with get_db_connection() as conn:
            # 1. Idempotency Check
            if idempotency_key:
                row = conn.execute("""
                SELECT * FROM jobs
                WHERE idempotency_key = ? AND status IN ('queued', 'preparing', 'loading_model', 'processing', 'running', 'paused')
                ORDER BY start_timestamp DESC LIMIT 1;
                """, (idempotency_key,)).fetchone()
                if row:
                    logger.info(f"Returning existing active job {row['id']} for idempotency_key '{idempotency_key}'")
                    return self._row_to_dict(row)

            # Generate Job ID
            prefix = "job"
            if job_type == "voice_cloning":
                prefix = "vc"
            elif job_type == "documentary_generate_all":
                prefix = "doc"
            elif job_type == "tts_generation":
                prefix = "tts"
            elif job_type == "transcription":
                prefix = "tr"
            
            job_id = f"{prefix}_{datetime.now().strftime('%Y%m%d')}_{uuid.uuid4().hex[:8]}"

            conn.execute("""
            INSERT INTO jobs (
                id, job_type, project_id, voice_profile_id, selected_model,
                input_file_paths, output_file_paths, status, progress,
                current_stage, current_segment, total_segments,
                start_timestamp, last_update_timestamp, completion_timestamp,
                error_info, checkpoint_info, cancellation_state, idempotency_key, result_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                job_id,
                job_type,
                project_id,
                voice_profile_id,
                selected_model,
                json.dumps(input_file_paths or []),
                json.dumps(output_file_paths or []),
                "queued",
                0.0,
                name or f"Queued {job_type}",
                0,
                tot,
                now,
                now,
                None,
                None,
                json.dumps(checkpoint_info or {}),
                0,
                idempotency_key,
                "{}"
            ))
            conn.commit()

            row = conn.execute("SELECT * FROM jobs WHERE id = ?;", (job_id,)).fetchone()
            job_dict = self._row_to_dict(row)
            self._notify_subscribers(job_id, job_dict)
            return job_dict

    def update_job(
        self,
        job_id: str,
        status: Optional[str] = None,
        progress: Optional[float] = None,
        current_step: Optional[int] = None,
        current_segment: Optional[int] = None,
        total_segments: Optional[int] = None,
        current_stage: Optional[str] = None,
        message: Optional[str] = None,
        error_info: Optional[str] = None,
        error: Optional[str] = None,
        checkpoint_info: Optional[Dict[str, Any]] = None,
        result_json: Optional[Dict[str, Any]] = None,
        result: Optional[Any] = None,
        output_file_paths: Optional[List[str]] = None,
        voice_profile_id: Optional[str] = None,
        selected_model: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Updates persistent job status in SQLite and notifies subscribers.
        Maintains backwards compatibility with legacy parameters (current_step, message, result, error).
        """
        now = datetime.now().isoformat()
        stage = current_stage or message
        err = error_info or error
        res = result_json if result_json is not None else (result if isinstance(result, dict) else ({"result": result} if result is not None else None))
        seg = current_segment if current_segment is not None else current_step

        with get_db_connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?;", (job_id,)).fetchone()
            if not row:
                return None

            cur_total = total_segments if total_segments is not None else row["total_segments"]
            calc_progress = progress
            if calc_progress is None and seg is not None and cur_total > 0:
                calc_progress = min(100.0, round((seg / cur_total) * 100.0, 1))

            updates = ["last_update_timestamp = ?"]
            params = [now]

            if status is not None:
                updates.append("status = ?")
                params.append(status)
                if status in ("completed", "failed", "cancelled"):
                    updates.append("completion_timestamp = ?")
                    params.append(now)

            if calc_progress is not None:
                updates.append("progress = ?")
                params.append(float(calc_progress))

            if stage is not None:
                updates.append("current_stage = ?")
                params.append(str(stage))

            if seg is not None:
                updates.append("current_segment = ?")
                params.append(int(seg))

            if total_segments is not None:
                updates.append("total_segments = ?")
                params.append(int(total_segments))

            if err is not None:
                updates.append("error_info = ?")
                params.append(str(err))

            if checkpoint_info is not None:
                updates.append("checkpoint_info = ?")
                params.append(json.dumps(checkpoint_info))

            if res is not None:
                updates.append("result_json = ?")
                params.append(json.dumps(res))

            if output_file_paths is not None:
                updates.append("output_file_paths = ?")
                params.append(json.dumps(output_file_paths))

            if voice_profile_id is not None:
                updates.append("voice_profile_id = ?")
                params.append(str(voice_profile_id))

            if selected_model is not None:
                updates.append("selected_model = ?")
                params.append(str(selected_model))

            params.append(job_id)
            sql = f"UPDATE jobs SET {', '.join(updates)} WHERE id = ?;"
            conn.execute(sql, tuple(params))
            conn.commit()

            updated_row = conn.execute("SELECT * FROM jobs WHERE id = ?;", (job_id,)).fetchone()
            job_dict = self._row_to_dict(updated_row)
            self._notify_subscribers(job_id, job_dict)
            return job_dict

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves persistent job details from SQLite."""
        with get_db_connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?;", (job_id,)).fetchone()
            if not row:
                return None
            return self._row_to_dict(row)

    def get_active_jobs(self) -> List[Dict[str, Any]]:
        """Returns all jobs currently active or running."""
        with get_db_connection() as conn:
            rows = conn.execute("""
            SELECT * FROM jobs
            WHERE status IN ('queued', 'preparing', 'loading_model', 'processing', 'running', 'paused', 'cancellation_requested')
            ORDER BY start_timestamp DESC;
            """).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def list_jobs(self, limit: int = 50, job_type: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Lists recent jobs with optional filtering."""
        with get_db_connection() as conn:
            query = "SELECT * FROM jobs"
            clauses = []
            params = []
            if job_type:
                clauses.append("job_type = ?")
                params.append(job_type)
            if status:
                clauses.append("status = ?")
                params.append(status)
            if clauses:
                query += " WHERE " + " AND ".join(clauses)
            query += " ORDER BY start_timestamp DESC LIMIT ?;"
            params.append(limit)

            rows = conn.execute(query, tuple(params)).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def cancel_job(self, job_id: str) -> bool:
        """Requests cancellation of an active job at the next safe processing boundary."""
        with get_db_connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?;", (job_id,)).fetchone()
            if not row:
                return False
            now = datetime.now().isoformat()
            conn.execute("""
            UPDATE jobs
            SET cancellation_state = 1,
                status = 'cancelled',
                current_stage = 'Cancelled by user',
                completion_timestamp = ?,
                last_update_timestamp = ?
            WHERE id = ?;
            """, (now, now, job_id))
            conn.commit()

        self.cleanup_in_progress_artifacts(job_id)

        job_dict = self.get_job(job_id)
        if job_dict:
            self._notify_subscribers(job_id, job_dict)
        return True

    def pause_job(self, job_id: str) -> bool:
        """Pauses a running job at the next safe processing boundary."""
        with get_db_connection() as conn:
            now = datetime.now().isoformat()
            conn.execute("""
            UPDATE jobs
            SET status = 'paused',
                current_stage = 'Paused by user',
                last_update_timestamp = ?
            WHERE id = ? AND status IN ('running', 'processing', 'queued');
            """, (now, job_id))
            conn.commit()
        job_dict = self.get_job(job_id)
        if job_dict:
            self._notify_subscribers(job_id, job_dict)
            return True
        return False

    def resume_job(self, job_id: str) -> bool:
        """Resumes a paused or interrupted job."""
        with get_db_connection() as conn:
            now = datetime.now().isoformat()
            conn.execute("""
            UPDATE jobs
            SET status = 'running',
                current_stage = 'Resumed',
                last_update_timestamp = ?
            WHERE id = ? AND status IN ('paused', 'interrupted', 'resumable');
            """, (now, job_id))
            conn.commit()
        job_dict = self.get_job(job_id)
        if job_dict:
            self._notify_subscribers(job_id, job_dict)
            return True
        return False

    def is_cancelled(self, job_id: str) -> bool:
        """Helper for background workers to check if cancellation was requested."""
        job = self.get_job(job_id)
        if not job:
            return True
        return bool(job.get("cancellation_state") == 1 or job.get("status") in ("cancelled", "cancellation_requested"))

    def is_paused(self, job_id: str) -> bool:
        """Helper for background workers to check if job is paused."""
        job = self.get_job(job_id)
        if not job:
            return False
        return job.get("status") == "paused"

    def run_in_background(self, target_fn: Callable, *args, **kwargs) -> threading.Thread:
        """
        Executes an asynchronous task completely decoupled from any HTTP request or page component.
        Continues running independently on Windows CPU even if frontend browser tab is closed.
        """
        job_id = kwargs.get("job_id") or (args[0] if len(args) > 0 and isinstance(args[0], str) else None)

        def runner():
            try:
                target_fn(*args, **kwargs)
            except Exception as e:
                logger.error(f"Background task exception in job {job_id}: {e}", exc_info=True)
                if job_id:
                    self.update_job(
                        job_id,
                        status="failed",
                        error_info=str(e),
                        current_stage=f"Failed: {str(e)[:60]}"
                    )

        thread = threading.Thread(target=runner, daemon=True)
        thread.start()
        if job_id:
            with self.lock:
                self.active_threads[job_id] = thread
        return thread

    def subscribe_events(self, job_id: str) -> queue.Queue:
        """Allows long-polling or SSE event streaming for live job updates."""
        q = queue.Queue(maxsize=100)
        with self.lock:
            if job_id not in self.subscribers:
                self.subscribers[job_id] = []
            self.subscribers[job_id].append(q)
        return q

    def unsubscribe_events(self, job_id: str, q: queue.Queue):
        with self.lock:
            if job_id in self.subscribers and q in self.subscribers[job_id]:
                self.subscribers[job_id].remove(q)

    def _notify_subscribers(self, job_id: str, job_dict: Dict[str, Any]):
        with self.lock:
            subs = list(self.subscribers.get(job_id, []))
        for q in subs:
            try:
                q.put_nowait(job_dict)
            except queue.Full:
                pass

    def _row_to_dict(self, row: Any) -> Dict[str, Any]:
        """Converts an SQLite row to a normalized dictionary."""
        d = dict(row)
        try:
            d["input_file_paths"] = json.loads(d.get("input_file_paths") or "[]")
        except:
            d["input_file_paths"] = []
        try:
            d["output_file_paths"] = json.loads(d.get("output_file_paths") or "[]")
        except:
            d["output_file_paths"] = []
        try:
            d["checkpoint_info"] = json.loads(d.get("checkpoint_info") or "{}")
        except:
            d["checkpoint_info"] = {}
        try:
            d["result_json"] = json.loads(d.get("result_json") or "{}")
        except:
            d["result_json"] = {}

        # Provide backwards compatible aliases expected by legacy components
        d["message"] = d.get("current_stage", "")
        d["current_step"] = d.get("current_segment", 0)
        d["total_steps"] = d.get("total_segments", 1)
        d["is_cancelled"] = bool(d.get("cancellation_state") == 1 or d.get("status") == "cancelled")
        d["is_paused"] = bool(d.get("status") == "paused")
        d["result"] = d.get("result_json")
        d["error"] = d.get("error_info")
        return d

# Global Singleton
job_manager = PersistentJobManager()
