@echo off
setlocal enabledelayedexpansion
title Local Voice Studio - Windows Installer

echo ================================================================
echo          LOCAL VOICE STUDIO - OFFLINE AI VOICE SUITE
echo               Self-Hosted ElevenLabs Alternative
echo ================================================================
echo.

:: 1. Check Windows Version
echo [1/8] Verifying Windows Environment...
ver | findstr /i "10\. 11\." >nul
if %errorlevel% neq 0 (
    echo [WARNING] Recommended for Windows 10 or Windows 11 64-bit.
) else (
    echo [OK] Windows 10/11 64-bit confirmed.
)

:: 2. Detect Python
echo [2/8] Detecting Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python was not found in PATH!
    echo Please install Python 3.10, 3.11, or 3.12 from python.org and ensure "Add Python to PATH" is checked.
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version') do echo [OK] Found %%i

:: 3. Prepare Directory Structure
echo [3/8] Preparing storage directories...
cd /d "%~dp0\.."
if not exist "storage\recordings" mkdir "storage\recordings"
if not exist "storage\voice_profiles" mkdir "storage\voice_profiles"
if not exist "storage\projects" mkdir "storage\projects"
if not exist "storage\generated_audio" mkdir "storage\generated_audio"
if not exist "storage\exports" mkdir "storage\exports"
if not exist "storage\cache" mkdir "storage\cache"
if not exist "models\kokoro" mkdir "models\kokoro"
if not exist "models\openvoice" mkdir "models\openvoice"
if not exist "backend\app\bin" mkdir "backend\app\bin"
echo [OK] Storage directories created.

:: 4. Virtual Environment
echo [4/8] Setting up Python virtual environment...
if not exist "backend\venv\Scripts\python.exe" (
    echo Creating virtual environment in backend\venv...
    python -m venv backend\venv
)
echo [OK] Virtual environment ready.

:: 5. Install Dependencies
echo [5/8] Installing core dependencies (PyTorch CPU, FastAPI, Librosa, Kokoro, ONNX Runtime)...
call backend\venv\Scripts\pip install --upgrade pip
call backend\venv\Scripts\pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
call backend\venv\Scripts\pip install numpy scipy soundfile "av>=11,<14" librosa pydub fastapi uvicorn pydantic aiofiles python-multipart imageio-ffmpeg requests psutil kokoro-onnx onnxruntime faster-whisper inflect unidecode eng_to_ipa
call backend\venv\Scripts\pip uninstall -y hf-xet >nul 2>&1

:: 6. Verify and Deploy FFmpeg
echo [6/8] Verifying local FFmpeg binary...
backend\venv\Scripts\python.exe -c "import imageio_ffmpeg, shutil, os; exe = imageio_ffmpeg.get_ffmpeg_exe(); shutil.copy(exe, 'backend/app/bin/ffmpeg.exe'); print('[OK] FFmpeg deployed to backend/app/bin/ffmpeg.exe')"

:: 7. Initialize SQLite Database
echo [7/8] Initializing SQLite database and system presets...
backend\venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from app.database.db import init_db; init_db(); print('[OK] SQLite database initialized successfully.')"

:: 8. Build Frontend
echo [8/8] Building production frontend UI...
if exist "frontend\node_modules" (
    cd frontend
    call npm run build
    cd ..
) else (
    echo Installing frontend node modules...
    cd frontend
    call npm install
    call npm run build
    cd ..
)

echo.
echo ================================================================
echo     INSTALLATION COMPLETE! Local Voice Studio is Ready!
echo ================================================================
echo Run 'start.bat' to launch the studio in your browser.
echo.
pause
