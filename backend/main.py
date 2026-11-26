import os
import sys
import logging
from pathlib import Path

# Add backend directory to sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.core.config import STORAGE_DIR, CORS_ORIGINS, HOST, PORT
from app.database.db import init_db
from app.api.routes_hardware import router as hardware_router
from app.api.routes_models import router as models_router
from app.api.routes_voices import router as voices_router
from app.api.routes_tts import router as tts_router
from app.api.routes_documentary import router as documentary_router
from app.api.routes_audio import router as audio_router
from app.api.routes_projects import router as projects_router
from app.api.routes_transcription import router as transcription_router
from app.api.routes_pronunciations import router as pronunciations_router
from app.api.routes_jobs import router as jobs_router
from app.api.routes_storage import router as storage_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("local_voice_studio")

app = FastAPI(
    title="Local Voice Studio",
    description="Offline, self-hosted, API-free ElevenLabs-style AI Voice Generation platform.",
    version="1.0.0"
)

# Enable CORS for internal localhost frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Database on Startup
@app.on_event("startup")
def on_startup():
    logger.info("Initializing Local Voice Studio Database...")
    init_db()
    logger.info("Database initialized successfully.")

# Mount Storage Directory for audio streaming and previews
app.mount("/storage", StaticFiles(directory=str(STORAGE_DIR)), name="storage")

# Include API Routers
app.include_router(hardware_router)
app.include_router(models_router)
app.include_router(voices_router)
app.include_router(tts_router)
app.include_router(documentary_router)
app.include_router(audio_router)
app.include_router(projects_router)
app.include_router(transcription_router)
app.include_router(pronunciations_router)
app.include_router(jobs_router)
app.include_router(storage_router)

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "app": "Local Voice Studio",
        "offline": True,
        "api_free": True
    }

# Serve Frontend static build if present
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_frontend(full_path: str):
        file_path = FRONTEND_DIST / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(FRONTEND_DIST / "index.html")

if __name__ == "__main__":
    import uvicorn
    logger.info(f"Starting Local Voice Studio on http://{HOST}:{PORT}")
    uvicorn.run("main:app", host=HOST, port=PORT, reload=False, log_level="info")
