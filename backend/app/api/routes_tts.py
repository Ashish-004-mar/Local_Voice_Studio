import os
import uuid
import time
import hashlib
import logging
from pathlib import Path
from typing import Optional, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import soundfile as sf
from datetime import datetime

from ..core.config import GENERATED_AUDIO_DIR
from ..database.db import get_db_connection
from ..engines.kokoro.service import kokoro_service
from ..engines.openvoice.service import openvoice_service
from ..voice.service import voice_service
from ..jobs.manager import job_manager

logger = logging.getLogger("local_voice_studio.api.tts")

router = APIRouter(prefix="/api/tts", tags=["Text-to-Speech"])


def _load_db_pronunciations(explicit: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
    if explicit:
        return explicit
    try:
        with get_db_connection() as conn:
            rows = conn.execute("SELECT word, replacement FROM pronunciations WHERE enabled = 1;").fetchall()
            if rows:
                return {r["word"]: r["replacement"] for r in rows if r["word"] and r["replacement"]}
    except Exception:
        pass
    return None


class GenerateTTSRequest(BaseModel):
    text: str
    voice_id: str = "af_heart"
    speed: float = 1.0
    similarity: float = 0.3
    pronunciations: Optional[Dict[str, str]] = None
    project_id: Optional[str] = None
    requested_engine: Optional[str] = None


def _execute_tts_generation(
    req: GenerateTTSRequest,
    gen_id: str,
    out_wav: Path,
    progress_callback=None,
    cancel_check=None
) -> Dict:
    from ..engines.router import engine_router
    from ..audio.audio_utils import validate_synthesized_speech
    from ..core.file_manager import file_manager

    t_start = time.time()
    pron = _load_db_pronunciations(req.pronunciations)
    samples, sr, duration, model_name, voice_display_name = engine_router.synthesize_speech(
        text=req.text,
        voice_id=req.voice_id,
        speed=req.speed,
        similarity=req.similarity,
        pronunciations=pron,
        output_wav_path=out_wav,
        progress_callback=progress_callback,
        cancel_check=cancel_check,
        requested_engine=req.requested_engine,
    )

    if cancel_check and cancel_check():
        raise InterruptedError("Speech generation cancelled by user.")

    is_ok, reason, _ = validate_synthesized_speech(out_wav if out_wav.exists() else samples, sr)
    if not is_ok:
        if out_wav.exists():
            try:
                out_wav.unlink()
            except Exception:
                pass
        raise RuntimeError(f"Generated audio failed validation: {reason}")

    gen_time_ms = int((time.time() - t_start) * 1000)

    now = datetime.now().isoformat()
    with get_db_connection() as conn:
        conn.execute("""
        INSERT INTO generations (
            id, voice_id, voice_name, project_id, text, model_used,
            speed, audio_path, duration, generation_time_ms, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            gen_id, req.voice_id, voice_display_name, req.project_id,
            req.text, model_name, req.speed, str(out_wav),
            round(duration, 2), gen_time_ms, now
        ))
        conn.commit()

    file_manager.register_file(out_wav, owner_type="tts", owner_id=gen_id, category="tts_output")

    rel_url = f"/storage/generated_audio/tts/{out_wav.name}"
    return {
        "id": gen_id,
        "audio_url": rel_url,
        "duration": round(duration, 2),
        "generation_time_ms": gen_time_ms,
        "model_used": model_name,
        "voice_name": voice_display_name
    }


@router.post("/generate")
def generate_speech(req: GenerateTTSRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    out_dir = GENERATED_AUDIO_DIR / "tts"
    out_dir.mkdir(parents=True, exist_ok=True)
    gen_id = f"gen_{uuid.uuid4().hex[:12]}"
    out_wav = out_dir / f"{gen_id}.wav"

    try:
        return _execute_tts_generation(req, gen_id, out_wav)
    except ValueError as ve:
        if out_wav.exists():
            out_wav.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        if out_wav.exists():
            out_wav.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Generation failed: {e}")


def _run_tts_worker_task(job_id: str, req_data: dict):
    gen_id = f"gen_{uuid.uuid4().hex[:12]}"
    out_dir = GENERATED_AUDIO_DIR / "tts"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_wav = out_dir / f"{gen_id}.wav"
    job_manager.register_in_progress_artifact(job_id, str(out_wav))
    try:
        req = GenerateTTSRequest(**req_data)

        job_manager.update_job(
            job_id,
            status="running",
            progress=2.0,
            current_stage="Preparing text & loading voice model..."
        )

        def _on_progress(current_step: int, total_steps: int, stage_msg: str):
            pct = max(2.0, min(98.0, round((current_step / max(total_steps, 1)) * 100.0, 1)))
            job_manager.update_job(
                job_id,
                status="running",
                progress=pct,
                current_segment=current_step,
                total_segments=total_steps,
                current_stage=stage_msg
            )

        def _is_cancelled() -> bool:
            return job_manager.is_cancelled(job_id)

        result = _execute_tts_generation(
            req,
            gen_id,
            out_wav,
            progress_callback=_on_progress,
            cancel_check=_is_cancelled
        )

        if job_manager.is_cancelled(job_id):
            job_manager.cleanup_in_progress_artifacts(job_id)
            with get_db_connection() as conn:
                conn.execute("DELETE FROM generations WHERE id = ?;", (gen_id,))
                conn.commit()
            return

        job_manager.update_job(
            job_id,
            status="completed",
            progress=100.0,
            current_stage=f"Completed {result['duration']}s audio ({result['voice_name']})",
            selected_model=result.get("model_used"),
            result_json=result,
            output_file_paths=[str(out_wav)]
        )
    except InterruptedError:
        logger.info(f"TTS job {job_id} cancelled by user. Cleaning up partial file {out_wav.name}...")
        job_manager.cleanup_in_progress_artifacts(job_id)
        if out_wav.exists():
            out_wav.unlink(missing_ok=True)
        with get_db_connection() as conn:
            conn.execute("DELETE FROM generations WHERE id = ?;", (gen_id,))
            conn.commit()
    except Exception as e:
        logger.error(f"TTS background job {job_id} failed: {e}", exc_info=True)
        if out_wav.exists():
            out_wav.unlink(missing_ok=True)
        job_manager.update_job(
            job_id,
            status="failed",
            error_info=str(e),
            current_stage=f"Generation failed: {str(e)[:80]}"
        )


@router.post("/generate-job")
def start_tts_generation_job(req: GenerateTTSRequest):
    """Starts an asynchronous, persistent background TTS job so long scripts never time out or stall silently."""
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    text_hash = hashlib.md5(f"{req.voice_id}|{req.speed}|{req.similarity}|{req.text.strip()}".encode("utf-8")).hexdigest()[:10]
    idempotency_key = f"tts_{text_hash}"

    job = job_manager.create_job(
        job_type="tts_generation",
        name=f"TTS: {req.text.strip()[:36]}...",
        voice_profile_id=req.voice_id,
        idempotency_key=idempotency_key
    )

    if job.get("status") in ("running", "processing", "loading_model"):
        return {"job_id": job["id"], "status": job["status"], "reconnected": True}

    job_manager.run_in_background(_run_tts_worker_task, job["id"], req.dict())
    return {"job_id": job["id"], "status": "queued", "reconnected": False}

@router.get("/history")
def get_tts_history(limit: int = 50):
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM generations ORDER BY created_at DESC LIMIT ?;",
            (limit,)
        ).fetchall()
        results = []
        for r in rows:
            d = dict(r)
            if d.get("audio_path"):
                d["audio_url"] = f"/storage/generated_audio/tts/{Path(d['audio_path']).name}"
            results.append(d)
        return results

@router.delete("/history/{gen_id}")
def delete_tts_generation(gen_id: str):
    from ..core.file_manager import file_manager
    with get_db_connection() as conn:
        row = conn.execute("SELECT audio_path FROM generations WHERE id = ?;", (gen_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Generation record not found")

        audio_path_str = row["audio_path"]
        del_res = {"deleted": True, "verified_removed": True, "bytes_recovered": 0}
        if audio_path_str:
            del_res = file_manager.safe_delete_file(audio_path_str, ignore_owner_type="tts", ignore_owner_id=gen_id)

        conn.execute("DELETE FROM generations WHERE id = ?;", (gen_id,))
        conn.commit()
    return {"status": "deleted", "id": gen_id, **del_res}

@router.delete("/history")
def clear_all_tts_history():
    from ..core.file_manager import file_manager
    recovered = 0
    with get_db_connection() as conn:
        rows = conn.execute("SELECT id, audio_path FROM generations;").fetchall()
        for r in rows:
            if r["audio_path"]:
                res = file_manager.safe_delete_file(r["audio_path"], ignore_owner_type="tts", ignore_owner_id=r["id"])
                recovered += res.get("bytes_recovered", 0)
        conn.execute("DELETE FROM generations;")
        conn.commit()
    return {"status": "cleared", "bytes_recovered": recovered}
