import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
BACKEND_DIR = BASE_DIR / "backend"
MODELS_DIR = BASE_DIR / "models"
STORAGE_DIR = BASE_DIR / "storage"
RECORDINGS_DIR = STORAGE_DIR / "recordings"
VOICE_PROFILES_DIR = STORAGE_DIR / "voice_profiles"
PROJECTS_DIR = STORAGE_DIR / "projects"
GENERATED_AUDIO_DIR = STORAGE_DIR / "generated_audio"
EXPORTS_DIR = STORAGE_DIR / "exports"
CACHE_DIR = STORAGE_DIR / "cache"
BIN_DIR = BACKEND_DIR / "app" / "bin"

# Ensure all directories exist
for d in [
    MODELS_DIR,
    STORAGE_DIR,
    RECORDINGS_DIR,
    VOICE_PROFILES_DIR,
    PROJECTS_DIR,
    GENERATED_AUDIO_DIR,
    EXPORTS_DIR,
    CACHE_DIR,
    BIN_DIR
]:
    d.mkdir(parents=True, exist_ok=True)

# Path to local FFmpeg binary
FFMPEG_EXE = BIN_DIR / "ffmpeg.exe"
if not FFMPEG_EXE.exists():
    # Fallback to system ffmpeg if available
    import shutil
    sys_ffmpeg = shutil.which("ffmpeg")
    if sys_ffmpeg:
        FFMPEG_EXE = Path(sys_ffmpeg)

DATABASE_PATH = STORAGE_DIR / "local_voice_studio.db"

# Server configuration
HOST = os.environ.get("LVS_HOST", "127.0.0.1")
PORT = int(os.environ.get("LVS_PORT", 8000))
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000"
]
