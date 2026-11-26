# Local Voice Studio - Technical Architecture

## Architecture Diagram

```
+-------------------------------------------------------------------------+
|                           LOCAL VOICE STUDIO                            |
|                 (100% Offline Desktop-Grade Application)                |
+-------------------------------------------------------------------------+

   +-------------------------------------------------------------------+
   |                     FRONTEND (React + Vite)                       |
   |  - TypeScript, Tailwind CSS, Zustand State Management             |
   |  - ElevenLabs / Descript Studio Interface                         |
   |  - WaveSurfer & HTML5 Audio Visualization Canvas                  |
   +----------------------------------+--------------------------------+
                                      | Localhost HTTP / REST API
                                      v
   +-------------------------------------------------------------------+
   |                    BACKEND (Python FastAPI)                       |
   |  - Modular API Routers (/api/voices, /api/documentary, /api/tts)  |
   |  - Hardware Detector (CPU Cores, RAM, Disk, Operating Mode)       |
   |  - Background Job Manager (Thread-safe Async Queue)               |
   |  - SQLite Database Manager (WAL Mode, Foreign Keys)               |
   +----------------------------------+--------------------------------+
                                      |
         +----------------------------+----------------------------+
         |                            |                            |
         v                            v                            v
+------------------+       +----------------------+      +--------------------+
|  BASE TTS ENGINE |       | VOICE CLONING ENGINE |      | TRANSCRIPTION / FX |
|  Kokoro 82M ONNX |       |    OpenVoice V2      |      |  Faster-Whisper    |
|  - 54 Narrators  |       | - ToneColorConverter |      |  - Word Timestamps |
|  - 24kHz Audio   |       | - Speaker Embeddings |      |  - SRT / VTT Gen   |
|  - 0.51 RTF CPU  |       | - ~560 MB RAM CPU    |      |  - FFmpeg v9.0.2   |
+------------------+       +----------------------+      +--------------------+
         |                            |                            |
         +----------------------------+----------------------------+
                                      |
                                      v
   +-------------------------------------------------------------------+
   |                       LOCAL STORAGE LAYER                         |
   |  - storage/local_voice_studio.db (SQLite database)                |
   |  - storage/voice_profiles/{id}/se.pth (Speaker embeddings)        |
   |  - storage/projects/{id}/master_narration.wav (Master Audio)      |
   |  - storage/exports/ (Broadcast 24-bit 48kHz WAV / 320kbps MP3)    |
   +-------------------------------------------------------------------+
```

---

## Component Breakdown

### 1. Frontend
- **Framework:** React 19 + TypeScript + Vite.
- **Styling:** Tailwind CSS with custom studio theme (ElevenLabs dark mode aesthetic).
- **State Management:** Zustand store (`useStudioStore`) managing active project, selected voice, audio player, and hardware telemetry.
- **Serving:** Static compiled SPA bundle served directly by FastAPI from `frontend/dist` on port 8000.

### 2. Backend & Core Services
- **Framework:** FastAPI with Uvicorn server, Pydantic data schemas, structured logging.
- **Database:** SQLite in WAL (Write-Ahead-Logging) mode with connection pooling.
- **Hardware Detection:** `HardwareDetector` dynamically profiles CPU cores, RAM, and disk space to assign operating modes:
  - *Low-Memory:* < 10GB RAM (unloads models dynamically).
  - *Standard:* 10GB – 24GB RAM (keeps models ready in memory, sequential queue).
  - *High-Memory:* > 24GB RAM (parallel worker processing).

### 3. AI Inference Engines (CPU Optimized)
- **Base Text-to-Speech:** `kokoro-onnx` running the 82M StyleTTS2 architecture. Delivers 24kHz broadcast-quality speech with 54 voices at Real-Time Factor (RTF) of ~0.5 on CPU (faster than real-time).
- **Voice Cloning:** `OpenVoice V2 ToneColorConverter` running on PyTorch CPU. Extracts 256-dimensional speaker embeddings (`se.pth`) from reference human voice samples and transfers vocal timbre onto synthesized speech without training a new model.
- **Speech-to-Text:** `faster-whisper` running CTranslate2 INT8 quantization on CPU. Generates synchronized word timestamps, plaintext transcripts, and SRT/VTT subtitles.
- **Audio Processing:** Local standalone `ffmpeg.exe` binary (version 9.0.2) performing EBU R128 (-14 LUFS) loudness normalization, 24-bit 48kHz PCM export, multi-track channel mixing, and MP3/FLAC encoding.
