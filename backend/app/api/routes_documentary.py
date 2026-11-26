import logging
import time
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from ..documentary.service import documentary_service
from ..database.db import get_db_connection
from ..jobs.manager import job_manager

logger = logging.getLogger("local_voice_studio.api.documentary")

router = APIRouter(prefix="/api/documentary", tags=["Documentary Studio"])

class SegmentScriptRequest(BaseModel):
    project_id: str
    script: str
    default_pause: float = 0.5

class UpdateSegmentRequest(BaseModel):
    text: Optional[str] = None
    pause_after: Optional[float] = None
    chapter_name: Optional[str] = None

@router.post("/segment")
def segment_script(req: SegmentScriptRequest):
    try:
        segments = documentary_service.auto_segment_project(
            project_id=req.project_id,
            script=req.script,
            default_pause=req.default_pause
        )
        return segments
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{project_id}/segments")
def get_segments(project_id: str):
    return documentary_service.get_project_segments(project_id)

@router.put("/segments/{segment_id}")
def update_segment(segment_id: str, req: UpdateSegmentRequest):
    with get_db_connection() as conn:
        seg = conn.execute("SELECT * FROM segments WHERE id = ?;", (segment_id,)).fetchone()
        if not seg:
            raise HTTPException(status_code=404, detail="Segment not found")
        
        new_text = req.text if req.text is not None else seg["text"]
        new_pause = req.pause_after if req.pause_after is not None else seg["pause_after"]
        new_chapter = req.chapter_name if req.chapter_name is not None else seg["chapter_name"]

        conn.execute("""
        UPDATE segments
        SET text = ?, pause_after = ?, chapter_name = ?
        WHERE id = ?;
        """, (new_text, new_pause, new_chapter, segment_id))
        conn.commit()

        updated = conn.execute("SELECT * FROM segments WHERE id = ?;", (segment_id,)).fetchone()
        return dict(updated)

@router.post("/segments/{segment_id}/generate")
def generate_single_segment(segment_id: str):
    try:
        result = documentary_service.generate_segment_audio(segment_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def _run_generate_all_job(job_id: str, project_id: str):
    segments = documentary_service.get_project_segments(project_id)
    pending_segments = [s for s in segments if s["status"] != "completed"]
    total = len(pending_segments)
    
    job_manager.update_job(job_id, status="running", message=f"Starting generation of {total} segments...")

    for idx, seg in enumerate(pending_segments, start=1):
        job = job_manager.get_job(job_id)
        if job and job.get("is_cancelled"):
            logger.info(f"Job {job_id} cancelled.")
            break

        # If paused, wait until resumed or cancelled
        while True:
            job = job_manager.get_job(job_id)
            if not job or job.get("is_cancelled"):
                break
            if not job.get("is_paused"):
                break
            time.sleep(0.5)

        try:
            job_manager.update_job(
                job_id,
                current_step=idx,
                message=f"Generating segment {idx}/{total}: {seg['chapter_name']} ({seg['word_count']} words)"
            )
            documentary_service.generate_segment_audio(
                seg["id"],
                cancel_check=lambda: job_manager.is_cancelled(job_id),
                job_id=job_id,
            )
        except InterruptedError:
            logger.info(f"Documentary job {job_id} cancelled during segment {seg['id']}.")
            job_manager.cleanup_in_progress_artifacts(job_id)
            return
        except Exception as e:
            logger.error(f"Error generating segment {seg['id']}: {e}")

    if job_manager.is_cancelled(job_id):
        job_manager.cleanup_in_progress_artifacts(job_id)
        return

    job_manager.update_job(
        job_id,
        current_step=total,
        status="completed",
        message=f"Successfully generated all {total} segments."
    )

@router.post("/{project_id}/generate-all")
def generate_all_segments(project_id: str):
    segments = documentary_service.get_project_segments(project_id)
    pending = [s for s in segments if s["status"] != "completed"]
    if not pending:
        return {"message": "All segments are already completed."}

    job = job_manager.create_job(
        job_type="documentary_generate_all",
        name=f"Generate All Segments ({project_id})",
        project_id=project_id,
        total_segments=len(pending)
    )
    job_id = job["id"] if isinstance(job, dict) else job
    job_manager.run_in_background(_run_generate_all_job, job_id, project_id)
    return {"job_id": job_id, "total_segments": len(pending)}

@router.post("/{project_id}/assemble")
def assemble_narration(project_id: str):
    try:
        res = documentary_service.assemble_project_narration(project_id)
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/presets")
def list_presets():
    with get_db_connection() as conn:
        rows = conn.execute("SELECT * FROM presets ORDER BY is_system DESC, name ASC;").fetchall()
        return [dict(r) for r in rows]
