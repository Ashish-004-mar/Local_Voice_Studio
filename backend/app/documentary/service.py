import os
import re
import uuid
import time
import logging
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
import soundfile as sf
import numpy as np
import librosa
from datetime import datetime

from ..core.config import PROJECTS_DIR, GENERATED_AUDIO_DIR
from ..database.db import get_db_connection
from ..engines.kokoro.service import kokoro_service
from ..engines.openvoice.service import openvoice_service
from ..voice.service import voice_service

logger = logging.getLogger(__name__)

WORDS_PER_MINUTE = 145.0  # Standard documentary narration pace

class DocumentaryService:
    @staticmethod
    def estimate_duration(word_count: int, speed: float = 1.0) -> float:
        if word_count <= 0:
            return 0.0
        minutes = word_count / (WORDS_PER_MINUTE * speed)
        return round(minutes * 60.0, 2)

    @staticmethod
    def split_script_into_segments(script: str, default_pause: float = 0.5) -> List[Dict[str, Any]]:
        """
        Intelligently parses a long documentary script into ordered chapters and paragraph segments.
        Preserves sentence boundaries, chapter titles, and punctuation.
        """
        lines = script.strip().splitlines()
        segments = []
        current_chapter = "Introduction"
        current_paragraph_buffer = []

        def flush_buffer():
            nonlocal current_paragraph_buffer
            if current_paragraph_buffer:
                paragraph_text = " ".join(current_paragraph_buffer).strip()
                if paragraph_text:
                    # Clean up multiple whitespaces
                    paragraph_text = re.sub(r'\s+', ' ', paragraph_text)
                    words = len(re.findall(r'\b\w+\b', paragraph_text))
                    est_dur = DocumentaryService.estimate_duration(words, 1.0)
                    segments.append({
                        "chapter_name": current_chapter,
                        "text": paragraph_text,
                        "word_count": words,
                        "estimated_duration": est_dur,
                        "pause_after": default_pause
                    })
                current_paragraph_buffer = []

        for line in lines:
            line_str = line.strip()
            if not line_str:
                # Blank line indicates paragraph boundary
                flush_buffer()
                continue

            # Detect chapter headings (e.g. "# Chapter 1", "Chapter 2:", "## Part II")
            chapter_match = re.match(r'^(?:#+\s*|Chapter\s+\d+:?\s*|Part\s+[IVX\d]+:?\s*)(.+)$', line_str, re.IGNORECASE)
            if chapter_match:
                flush_buffer()
                current_chapter = line_str.lstrip('#').strip()
                # If there were previous segments, assign a longer chapter transition pause to the preceding segment
                if segments:
                    segments[-1]["pause_after"] = 2.0
                continue

            current_paragraph_buffer.append(line_str)

        flush_buffer()
        return segments

    @staticmethod
    def auto_segment_project(project_id: str, script: str, default_pause: float = 0.5) -> List[Dict[str, Any]]:
        """Parses script and updates the project's segments in SQLite."""
        parsed_segments = DocumentaryService.split_script_into_segments(script, default_pause)
        now = datetime.now().isoformat()

        with get_db_connection() as conn:
            # Delete existing segments for this project
            conn.execute("DELETE FROM segments WHERE project_id = ?;", (project_id,))
            
            # Insert parsed segments
            for idx, seg in enumerate(parsed_segments, start=1):
                seg_id = f"seg_{uuid.uuid4().hex[:12]}"
                conn.execute("""
                INSERT INTO segments (
                    id, project_id, segment_order, chapter_name, text,
                    word_count, estimated_duration, status, pause_after,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?);
                """, (
                    seg_id,
                    project_id,
                    idx,
                    seg["chapter_name"],
                    seg["text"],
                    seg["word_count"],
                    seg["estimated_duration"],
                    seg["pause_after"],
                    now,
                    now
                ))
            
            # Update project script
            conn.execute("UPDATE projects SET script = ?, updated_at = ? WHERE id = ?;", (script, now, project_id))
            conn.commit()

        return DocumentaryService.get_project_segments(project_id)

    @staticmethod
    def get_project_segments(project_id: str) -> List[Dict[str, Any]]:
        with get_db_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM segments WHERE project_id = ? ORDER BY segment_order ASC;",
                (project_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def generate_segment_audio(segment_id: str, cancel_check=None, job_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Synthesizes audio for an individual segment using the project's selected voice and settings.
        Supports instant paragraph regeneration without re-synthesizing the entire documentary.
        """
        with get_db_connection() as conn:
            seg = conn.execute("SELECT * FROM segments WHERE id = ?;", (segment_id,)).fetchone()
            if not seg:
                raise ValueError(f"Segment not found: {segment_id}")
            seg_dict = dict(seg)
            
            proj = conn.execute("SELECT * FROM projects WHERE id = ?;", (seg_dict["project_id"],)).fetchone()
            if not proj:
                raise ValueError("Project not found")
            proj_dict = dict(proj)

        # Mark segment as processing
        now = datetime.now().isoformat()
        with get_db_connection() as conn:
            conn.execute("UPDATE segments SET status = 'processing', updated_at = ? WHERE id = ?;", (now, segment_id))
            conn.commit()

        seg_out_dir = GENERATED_AUDIO_DIR / "segments" / seg_dict["project_id"]
        seg_out_dir.mkdir(parents=True, exist_ok=True)
        output_wav = seg_out_dir / f"{segment_id}.wav"

        if job_id:
            from ..jobs.manager import job_manager
            job_manager.register_in_progress_artifact(job_id, str(output_wav))

        try:
            text = seg_dict["text"]
            speed = float(proj_dict.get("speed", 1.0))
            voice_id = proj_dict.get("selected_voice_id")

            from ..engines.router import engine_router
            from ..core.file_manager import file_manager
            samples, sr, duration, model_used, display_name = engine_router.synthesize_speech(
                text=text,
                voice_id=voice_id or "hm_omega",
                speed=speed,
                language=proj_dict.get("language"),
                output_wav_path=output_wav,
                cancel_check=cancel_check,
            )

            if cancel_check and cancel_check():
                raise InterruptedError("Segment generation cancelled by user.")

            info = sf.info(str(output_wav))
            now = datetime.now().isoformat()
            
            with get_db_connection() as conn:
                conn.execute("""
                UPDATE segments
                SET status = 'completed', audio_path = ?, duration = ?, error_message = NULL, updated_at = ?
                WHERE id = ?;
                """, (str(output_wav), round(info.duration, 2), now, segment_id))
                conn.commit()

            file_manager.register_file(output_wav, owner_type="project", owner_id=seg_dict["project_id"], category="project_segment")

            logger.info(f"Generated segment {segment_id} ({info.duration:.2f}s)")
            return {
                "segment_id": segment_id,
                "status": "completed",
                "audio_path": str(output_wav),
                "duration": round(info.duration, 2)
            }

        except InterruptedError:
            if output_wav.exists():
                output_wav.unlink(missing_ok=True)
            with get_db_connection() as conn:
                conn.execute(
                    "UPDATE segments SET status = 'pending', updated_at = ? WHERE id = ?;",
                    (datetime.now().isoformat(), segment_id),
                )
                conn.commit()
            raise
        except Exception as e:
            if output_wav.exists():
                output_wav.unlink(missing_ok=True)
            logger.error(f"Failed to generate segment {segment_id}: {e}", exc_info=True)
            with get_db_connection() as conn:
                conn.execute("""
                UPDATE segments
                SET status = 'failed', error_message = ?, updated_at = ?
                WHERE id = ?;
                """, (str(e), datetime.now().isoformat(), segment_id))
                conn.commit()
            raise e

    @staticmethod
    def assemble_project_narration(project_id: str) -> Dict[str, Any]:
        """
        Combines all completed segments into a unified master documentary audio file.
        Inserts configured silence pauses between paragraphs and chapters.
        """
        segments = DocumentaryService.get_project_segments(project_id)
        if not segments:
            raise ValueError("No segments found for this project.")

        completed_segments = [s for s in segments if s["status"] == "completed" and s["audio_path"] and os.path.exists(s["audio_path"])]
        if not completed_segments:
            raise ValueError("No completed segments available to assemble.")

        logger.info(f"Assembling {len(completed_segments)} segments for project {project_id}...")

        audio_chunks = []
        target_sr = None

        for seg in completed_segments:
            y, sr = librosa.load(seg["audio_path"], sr=target_sr, mono=True)
            if target_sr is None:
                target_sr = sr
            audio_chunks.append(y)

            # Insert documentary pause silence after segment
            pause_sec = float(seg.get("pause_after") or 0.5)
            if pause_sec > 0:
                silence_samples = int(target_sr * pause_sec)
                audio_chunks.append(np.zeros(silence_samples, dtype=np.float32))

        # Concatenate master audio
        master_audio = np.concatenate(audio_chunks)
        master_dir = PROJECTS_DIR / project_id
        master_dir.mkdir(parents=True, exist_ok=True)
        master_wav_path = master_dir / "master_narration.wav"

        sf.write(str(master_wav_path), master_audio, target_sr, subtype='PCM_16')
        total_duration = len(master_audio) / target_sr

        now = datetime.now().isoformat()
        with get_db_connection() as conn:
            conn.execute("""
            UPDATE projects
            SET assembled_audio_path = ?, assembled_duration = ?, updated_at = ?
            WHERE id = ?;
            """, (str(master_wav_path), round(total_duration, 2), now, project_id))
            conn.commit()

        logger.info(f"Assembled master narration: {master_wav_path} ({total_duration:.2f}s)")
        return {
            "project_id": project_id,
            "assembled_audio_path": str(master_wav_path),
            "total_duration": round(total_duration, 2),
            "segments_count": len(completed_segments)
        }

documentary_service = DocumentaryService()
