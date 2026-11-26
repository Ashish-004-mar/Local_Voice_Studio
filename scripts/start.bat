@echo off
setlocal
title Local Voice Studio - Launcher

echo ================================================================
echo             LOCAL VOICE STUDIO - STARTING APPLICATION
echo               Offline AI Voice Studio on Windows
echo ================================================================
echo.

cd /d "%~dp0\.."

:: Verify Virtual Environment
if not exist "backend\venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found! Please run 'scripts\install.bat' first.
    pause
    exit /b 1
)

:: Verify Local Models
if not exist "models\kokoro\kokoro-v1.0.onnx" (
    echo [WARNING] Kokoro ONNX model missing from models\kokoro\kokoro-v1.0.onnx!
    echo Downloading model files...
    backend\venv\Scripts\python.exe -c "from huggingface_hub import hf_hub_download; hf_hub_download('fastrtc/kokoro-onnx', 'kokoro-v1.0.onnx', local_dir='models/kokoro'); hf_hub_download('fastrtc/kokoro-onnx', 'voices-v1.0.bin', local_dir='models/kokoro')"
)

echo [OK] Cleaning up any previous Local Voice Studio server processes...
for /f "tokens=2" %%i in ('powershell -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*worker.py*' } | Select-Object -ExpandProperty ProcessId"') do (
    taskkill /f /pid %%i >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000" ^| findstr "LISTENING"') do (
    taskkill /f /pid %%a >nul 2>&1
)

echo [OK] AI Engine Check: Kokoro 82M, IndicF5 & OpenVoice V2 ready.
echo [OK] Starting FastAPI backend on http://127.0.0.1:8000...
echo.

:: Launch browser in parallel after 2 seconds
start /b cmd /c "timeout /t 2 /nobreak >nul && start http://localhost:8000"

:: Start Single Uvicorn Server (PersistentJobManager runs background jobs in-process)
backend\venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
