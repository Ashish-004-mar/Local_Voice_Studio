@echo off
setlocal
title Local Voice Studio - Stop All Background Tasks

echo ================================================================
echo      STOPPING LOCAL VOICE STUDIO & BACKGROUND WORKERS
echo ================================================================
echo.

echo [1/2] Terminating Background Worker processes...
for /f "tokens=2" %%i in ('powershell -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*worker.py*' } | Select-Object -ExpandProperty ProcessId"') do (
    echo Terminating Worker PID %%i...
    taskkill /f /pid %%i >nul 2>&1
)

echo [2/2] Terminating FastAPI Backend processes on port 8000...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000" ^| findstr "LISTENING"') do (
    echo Terminating Backend PID %%a...
    taskkill /f /pid %%a >nul 2>&1
)

echo.
echo [OK] All Local Voice Studio backend processes and background workers stopped.
timeout /t 2 /nobreak >nul
