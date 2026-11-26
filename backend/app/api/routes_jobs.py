import asyncio
import json
import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..jobs.manager import job_manager

logger = logging.getLogger("local_voice_studio.api.jobs")

router = APIRouter(prefix="/api/jobs", tags=["Background Jobs"])

class CreateJobRequest(BaseModel):
    job_type: str
    name: Optional[str] = ""
    project_id: Optional[str] = None
    voice_profile_id: Optional[str] = None
    selected_model: Optional[str] = None
    input_file_paths: Optional[List[str]] = []
    output_file_paths: Optional[List[str]] = []
    total_segments: Optional[int] = 1
    idempotency_key: Optional[str] = None
    checkpoint_info: Optional[Dict[str, Any]] = None

@router.get("")
def list_jobs(
    limit: int = Query(50, ge=1, le=200),
    job_type: Optional[str] = None,
    status: Optional[str] = None
):
    """Lists recent persistent background jobs."""
    return job_manager.list_jobs(limit=limit, job_type=job_type, status=status)

@router.get("/active")
def get_active_jobs():
    """Returns all currently active (queued, running, processing, paused) background jobs."""
    return job_manager.get_active_jobs()

@router.post("")
def create_job(req: CreateJobRequest):
    """Creates a new persistent background job or returns existing active job if idempotency matches."""
    job = job_manager.create_job(
        job_type=req.job_type,
        name=req.name or f"Job {req.job_type}",
        project_id=req.project_id,
        voice_profile_id=req.voice_profile_id,
        selected_model=req.selected_model,
        input_file_paths=req.input_file_paths,
        output_file_paths=req.output_file_paths,
        total_segments=req.total_segments or 1,
        idempotency_key=req.idempotency_key,
        checkpoint_info=req.checkpoint_info
    )
    return job

@router.get("/{job_id}")
def get_job_status(job_id: str):
    """Retrieves full persistent job status, progress, and results."""
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@router.post("/{job_id}/cancel")
def cancel_job(job_id: str):
    """Safely requests cancellation of an active job."""
    success = job_manager.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"status": "cancelled", "job_id": job_id}

@router.post("/{job_id}/pause")
def pause_job(job_id: str):
    """Pauses a running job at the next safe processing boundary."""
    success = job_manager.pause_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail="Job not found or not pausable")
    return {"status": "paused", "job_id": job_id}

@router.post("/{job_id}/resume")
def resume_job(job_id: str):
    """Resumes an interrupted or paused job."""
    success = job_manager.resume_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail="Job not found or not resumable")
    return {"status": "resumed", "job_id": job_id}

@router.get("/{job_id}/events")
async def stream_job_events(job_id: str, request: Request):
    """
    Server-Sent Events (SSE) stream for real-time progress updates.
    Automatically closes on client disconnect without aborting the background job.
    """
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    q = job_manager.subscribe_events(job_id)

    async def event_generator():
        try:
            # Yield initial snapshot
            current_snap = job_manager.get_job(job_id)
            if current_snap:
                yield f"data: {json.dumps(current_snap)}\n\n"

            while True:
                if await request.is_disconnected():
                    break
                try:
                    # Non-blocking get with timeout
                    item = q.get_nowait()
                    yield f"data: {json.dumps(item)}\n\n"
                    if item.get("status") in ("completed", "failed", "cancelled"):
                        break
                except:
                    # No new event in queue, sleep briefly
                    await asyncio.sleep(0.5)
                    # Poll latest snapshot to ensure no dropped event
                    current = job_manager.get_job(job_id)
                    if current and current.get("status") in ("completed", "failed", "cancelled"):
                        yield f"data: {json.dumps(current)}\n\n"
                        break
        finally:
            job_manager.unsubscribe_events(job_id, q)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
