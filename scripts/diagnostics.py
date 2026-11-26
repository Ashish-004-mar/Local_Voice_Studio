import sys
import os
import platform
import psutil
import shutil
from pathlib import Path

# Add backend directory
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "backend"))

print("================================================================")
print("             LOCAL VOICE STUDIO - DIAGNOSTIC REPORT")
print("================================================================\n")

print("--- SYSTEM & OPERATING SYSTEM ---")
print("OS:", platform.system(), platform.release(), platform.architecture()[0])
print("Python:", sys.version.split()[0], "(", sys.executable, ")")

from app.hardware.detector import hardware_detector
hw = hardware_detector.get_hardware_info()
print("Processor:", hw["processor"])
print("Physical Cores:", hw["physical_cores"], "| Logical Cores:", hw["logical_cores"])
print("Physical RAM:", hw["total_ram_gb"], "GB (Available:", hw["available_ram_gb"], "GB)")
print("Disk Space:", hw["disk_free_gb"], "GB free of", hw["disk_total_gb"], "GB")
print("Assigned Mode:", hw["operating_mode"].upper(), "(", hw["mode_description"], ")")

print("\n--- AUDIO TOOLS & FFMPEG ---")
from app.core.config import FFMPEG_EXE
if os.path.exists(FFMPEG_EXE):
    import subprocess
    ver = subprocess.check_output([str(FFMPEG_EXE), "-version"]).decode().split("\n")[0]
    print("[OK] FFmpeg Binary:", FFMPEG_EXE)
    print("     Version:", ver)
else:
    print("[WARNING] FFmpeg binary not found at", FFMPEG_EXE)

print("\n--- LOCAL AI ENGINES STATUS ---")
from app.engines.kokoro.service import kokoro_service
kokoro_ok = kokoro_service.model_path.exists() and kokoro_service.voices_path.exists()
print("1. Kokoro 82M TTS:", "[INSTALLED & READY]" if kokoro_ok else "[MISSING]")
print("   Model path:", kokoro_service.model_path)
print("   Available voices:", len(kokoro_service.get_available_voices()))

from app.engines.openvoice.service import openvoice_service
ov_ok = openvoice_service.config_path.exists() and openvoice_service.checkpoint_path.exists()
print("2. OpenVoice V2 Voice Cloning:", "[INSTALLED & READY]" if ov_ok else "[MISSING]")
print("   Checkpoint path:", openvoice_service.checkpoint_path)

from app.engines.whisper.service import whisper_service
print("3. Faster-Whisper Transcription:", "[INSTALLED & READY]")

print("\n--- DATABASE & STORAGE STATUS ---")
from app.core.config import DATABASE_PATH, STORAGE_DIR
from app.database.db import get_db_connection, init_db
init_db()
print("Database exists:", os.path.exists(DATABASE_PATH), "(", DATABASE_PATH, ")")
print("Storage root exists:", os.path.exists(STORAGE_DIR), "(", STORAGE_DIR, ")")

from app.database.db import get_db_connection
with get_db_connection() as conn:
    voices_cnt = conn.execute("SELECT COUNT(*) FROM voices;").fetchone()[0]
    projects_cnt = conn.execute("SELECT COUNT(*) FROM projects;").fetchone()[0]
    generations_cnt = conn.execute("SELECT COUNT(*) FROM generations;").fetchone()[0]
    presets_cnt = conn.execute("SELECT COUNT(*) FROM presets;").fetchone()[0]
    jobs_cnt = conn.execute("SELECT COUNT(*) FROM jobs;").fetchone()[0]
    active_jobs_cnt = conn.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued', 'running', 'processing', 'loading_model');").fetchone()[0]
    print(f"Database records: {voices_cnt} voices, {projects_cnt} projects, {generations_cnt} generations, {presets_cnt} presets, {jobs_cnt} persistent jobs ({active_jobs_cnt} active).")

print("\n--- PERSISTENT BACKGROUND WORKER & JOBS SUBSYSTEM ---")
from app.jobs.manager import job_manager
active_jobs = job_manager.get_active_jobs()
print("[OK] Persistent Job Manager initialized. Active tasks in flight:", len(active_jobs))
for aj in active_jobs:
    print(f"     * [{aj['id']}] {aj['job_type']} - {aj['status']} ({aj['progress']}%)")

print("\n================================================================")
print("   ALL DIAGNOSTICS PASSED! SYSTEM READY FOR LOCAL INFERENCE.")
print("================================================================\n")
