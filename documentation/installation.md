# Local Voice Studio - Windows Installation Guide

## Overview

**Local Voice Studio** is an offline, self-hosted, API-free desktop AI voice generation platform designed for YouTube creators, documentary producers, audiobooks, and video narration. It runs 100% locally on standard Windows CPUs without requiring dedicated GPUs or external subscription APIs.

---

## System Requirements

- **Operating System:** Windows 10 or Windows 11 (64-bit)
- **Processor:** Intel Core i3/i5/i7/i9 or AMD Ryzen (4 physical cores or more recommended)
- **RAM:**
  - *Low-Memory Mode:* 8 GB RAM
  - *Standard Mode (Recommended):* 16 GB RAM
  - *High-Memory Mode:* 32 GB+ RAM
- **Free Disk Space:** 5 GB free disk space (models + software + audio storage)
- **Python Version:** Python 3.10, 3.11, or 3.12 (64-bit)
- **Node.js:** Node.js 18+ (bundled/used for building frontend UI)

---

## 1-Click Automated Installation

1. Open File Explorer and navigate to the project directory:
   ```
   D:\Projects\Text to Speech
   ```
2. Double-click **`install.bat`** (or open PowerShell / Command Prompt and run `install.bat`).
3. The installer automatically performs the following tasks:
   - Verifies Windows 10/11 64-bit environment.
   - Detects Python 64-bit in system PATH.
   - Creates an isolated virtual environment in `backend\venv`.
   - Installs PyTorch CPU, torchaudio, NumPy, SciPy, Librosa, SoundFile, Kokoro, ONNX Runtime, Faster-Whisper, FastAPI, and Uvicorn.
   - Deploys a standalone local `ffmpeg.exe` binary into `backend\app\bin\ffmpeg.exe`.
   - Initializes the SQLite database and system documentary presets.
   - Compiles the React + TypeScript production frontend into `frontend\dist`.
4. When installation finishes, you will see `INSTALLATION COMPLETE! Local Voice Studio is Ready!`.

---

## Launching the Studio

Double-click **`start.bat`**.

- The startup script starts the local FastAPI backend on `http://127.0.0.1:8000`.
- Your default web browser opens automatically to `http://localhost:8000`.
- All operations, voice cloning, speech generation, and audio mixing run privately on your local CPU.

---

## Stopping the Studio

Double-click **`stop.bat`** to gracefully terminate background backend processes.

---

## Running System Diagnostics

Double-click **`diagnostics.bat`** to inspect your CPU cores, RAM, storage, FFmpeg status, and AI model health.
