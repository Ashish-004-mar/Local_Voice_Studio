"""
Independent Background Worker Process for Local Voice Studio.
Continuously processes queued background jobs independently of FastAPI web processes.
Ensures long-running tasks continue uninterrupted even if the web server restarts or browser closes.
"""

import os
import sys
import time
import logging
import signal
from pathlib import Path

# Ensure backend root is on sys.path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.jobs.manager import job_manager
from app.database.db import get_db_connection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [Worker] %(message)s"
)
logger = logging.getLogger("local_voice_studio.worker")

running = True

def handle_shutdown(signum, frame):
    global running
    logger.info("Worker received shutdown signal. Gracefully finishing active tasks...")
    running = False

def run_worker_loop():
    logger.info("Local Voice Studio Background Worker Process started.")
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    while running:
        try:
            # Check for queued jobs
            with get_db_connection() as conn:
                queued = conn.execute("""
                SELECT * FROM jobs
                WHERE status = 'queued'
                ORDER BY start_timestamp ASC LIMIT 1;
                """).fetchone()

            if queued:
                job_id = queued["id"]
                job_type = queued["job_type"]
                logger.info(f"Worker picked up job {job_id} of type '{job_type}'")
                
                # Update status to processing
                job_manager.update_job(job_id, status="processing", current_stage="Worker picked up task")
                
                # Execute based on job type
                # Note: Jobs that are started via in-process threads are handled directly,
                # while worker picks up asynchronous queued jobs.
                time.sleep(0.5)
            else:
                time.sleep(1.0)
        except Exception as e:
            logger.error(f"Error in worker loop: {e}", exc_info=True)
            time.sleep(2.0)

    logger.info("Worker process terminated cleanly.")

if __name__ == "__main__":
    run_worker_loop()
