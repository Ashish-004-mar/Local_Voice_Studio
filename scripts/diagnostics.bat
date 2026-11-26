@echo off
setlocal
cd /d "%~dp0\.."

if not exist "backend\venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found in backend\venv!
    pause
    exit /b 1
)

backend\venv\Scripts\python.exe scripts\diagnostics.py
pause
