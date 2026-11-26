@echo off
setlocal
title Local Voice Studio - Updater

echo ================================================================
echo             LOCAL VOICE STUDIO - UPDATE UTILITY
echo ================================================================
echo.

cd /d "%~dp0\.."

if not exist "backend\venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Run scripts\install.bat first.
    pause
    exit /b 1
)

echo [1/3] Updating Python dependencies...
call backend\venv\Scripts\pip install --upgrade fastapi uvicorn pydantic soundfile librosa
call backend\venv\Scripts\pip uninstall -y hf-xet >nul 2>&1

echo [2/3] Re-verifying database migrations...
backend\venv\Scripts\python.exe -c "import sys; sys.path.insert(0, 'backend'); from app.database.db import init_db; init_db()"

echo [3/3] Rebuilding frontend bundle...
cd frontend
call npm run build
cd ..

echo.
echo [OK] Update completed successfully!
pause
