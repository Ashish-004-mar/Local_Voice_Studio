import os
import uuid
import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

from ..core.config import PROJECTS_DIR
from ..database.db import get_db_connection

logger = logging.getLogger(__name__)

class ProjectService:
    @staticmethod
    def create_project(
        title: str,
        script: str = "",
        selected_voice_id: Optional[str] = "af_heart",
        selected_model: str = "kokoro",
        language: str = "en-us",
        speed: float = 1.0,
        settings: Optional[Dict[str, Any]] = None,
        production_mode: str = "ai_cloning",
        recording_id: str = ""
    ) -> Dict[str, Any]:
        proj_id = f"proj_{uuid.uuid4().hex[:12]}"
        now = datetime.now().isoformat()
        settings_json = json.dumps(settings or {})

        with get_db_connection() as conn:
            conn.execute("""
            INSERT INTO projects (
                id, title, script, selected_voice_id, selected_model,
                production_mode, recording_id, language, speed, settings_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                proj_id, title, script, selected_voice_id, selected_model,
                production_mode, recording_id, language, speed, settings_json, now, now
            ))
            conn.commit()

        # Create project folder
        (PROJECTS_DIR / proj_id).mkdir(parents=True, exist_ok=True)
        return ProjectService.get_project(proj_id)

    @staticmethod
    def get_project(project_id: str) -> Optional[Dict[str, Any]]:
        with get_db_connection() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?;", (project_id,)).fetchone()
            if not row:
                return None
            res = dict(row)
            res["settings"] = json.loads(res["settings_json"]) if res.get("settings_json") else {}

            # Count segments and completed segments
            stats = conn.execute("""
            SELECT 
                COUNT(*) as total_segments,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed_segments,
                SUM(CASE WHEN status = 'completed' THEN duration ELSE 0.0 END) as total_duration
            FROM segments WHERE project_id = ?;
            """, (project_id,)).fetchone()

            res["total_segments"] = stats["total_segments"] or 0
            res["completed_segments"] = stats["completed_segments"] or 0
            res["calculated_duration"] = round(stats["total_duration"] or 0.0, 2)
            return res

    @staticmethod
    def list_projects() -> List[Dict[str, Any]]:
        with get_db_connection() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC;").fetchall()
            results = []
            for r in rows:
                p = dict(r)
                p["settings"] = json.loads(p["settings_json"]) if p.get("settings_json") else {}
                stats = conn.execute("""
                SELECT 
                    COUNT(*) as total_segments,
                    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed_segments,
                    SUM(CASE WHEN status = 'completed' THEN duration ELSE 0.0 END) as total_duration
                FROM segments WHERE project_id = ?;
                """, (p["id"],)).fetchone()
                p["total_segments"] = stats["total_segments"] or 0
                p["completed_segments"] = stats["completed_segments"] or 0
                p["calculated_duration"] = round(stats["total_duration"] or 0.0, 2)
                results.append(p)
            return results

    @staticmethod
    def update_project(
        project_id: str,
        title: Optional[str] = None,
        script: Optional[str] = None,
        selected_voice_id: Optional[str] = None,
        speed: Optional[float] = None,
        settings: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now().isoformat()
        with get_db_connection() as conn:
            p = conn.execute("SELECT * FROM projects WHERE id = ?;", (project_id,)).fetchone()
            if not p:
                return None
            
            new_title = title if title is not None else p["title"]
            new_script = script if script is not None else p["script"]
            new_voice = selected_voice_id if selected_voice_id is not None else p["selected_voice_id"]
            new_speed = speed if speed is not None else p["speed"]
            new_settings = json.dumps(settings) if settings is not None else p["settings_json"]

            conn.execute("""
            UPDATE projects
            SET title = ?, script = ?, selected_voice_id = ?, speed = ?, settings_json = ?, updated_at = ?
            WHERE id = ?;
            """, (new_title, new_script, new_voice, new_speed, new_settings, now, project_id))
            conn.commit()

        return ProjectService.get_project(project_id)

    @staticmethod
    def duplicate_project(project_id: str) -> Optional[Dict[str, Any]]:
        orig = ProjectService.get_project(project_id)
        if not orig:
            return None
        
        new_title = f"{orig['title']} (Copy)"
        new_proj = ProjectService.create_project(
            title=new_title,
            script=orig.get("script", ""),
            selected_voice_id=orig.get("selected_voice_id"),
            selected_model=orig.get("selected_model", "kokoro"),
            language=orig.get("language", "en-us"),
            speed=orig.get("speed", 1.0),
            settings=orig.get("settings", {})
        )

        # Clone segments if any
        with get_db_connection() as conn:
            segs = conn.execute("SELECT * FROM segments WHERE project_id = ? ORDER BY segment_order ASC;", (project_id,)).fetchall()
            now = datetime.now().isoformat()
            for s in segs:
                new_seg_id = f"seg_{uuid.uuid4().hex[:12]}"
                conn.execute("""
                INSERT INTO segments (
                    id, project_id, segment_order, chapter_name, text,
                    word_count, estimated_duration, status, pause_after,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?);
                """, (
                    new_seg_id, new_proj["id"], s["segment_order"], s["chapter_name"],
                    s["text"], s["word_count"], s["estimated_duration"], s["pause_after"],
                    now, now
                ))
            conn.commit()

        return ProjectService.get_project(new_proj["id"])

    @staticmethod
    def delete_project(project_id: str) -> bool:
        from ..core.config import GENERATED_AUDIO_DIR, EXPORTS_DIR
        from ..core.file_manager import file_manager

        with get_db_connection() as conn:
            proj = conn.execute("SELECT assembled_audio_path FROM projects WHERE id = ?;", (project_id,)).fetchone()
            segs = conn.execute("SELECT audio_path FROM segments WHERE project_id = ?;", (project_id,)).fetchall()
            conn.execute("DELETE FROM segments WHERE project_id = ?;", (project_id,))
            conn.execute("DELETE FROM projects WHERE id = ?;", (project_id,))
            conn.commit()

        # Safely delete exclusively owned audio files and project directories via FileManagerService
        if proj and proj["assembled_audio_path"]:
            file_manager.safe_delete_file(proj["assembled_audio_path"], ignore_owner_type="project", ignore_owner_id=project_id)
        for s in segs:
            if s["audio_path"]:
                file_manager.safe_delete_file(s["audio_path"], ignore_owner_type="project", ignore_owner_id=project_id)
        for folder in (GENERATED_AUDIO_DIR / "projects" / project_id, EXPORTS_DIR / project_id):
            if folder.exists() and folder.is_dir():
                file_manager.safe_delete_dir(folder, ignore_owner_type="project", ignore_owner_id=project_id)
        return True

project_service = ProjectService()
