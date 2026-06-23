@echo off
REM mapper.bat — starts the Ledger (BB-Mapper) API on http://localhost:8000
REM Creates a venv on first run, installs deps, then launches uvicorn.

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [setup] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create venv. Is Python installed and on PATH?
        pause
        exit /b 1
    )
)

echo [setup] Installing dependencies...
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency install failed. Check requirements.txt / your internet connection.
    pause
    exit /b 1
)

echo [start] Launching Ledger API on http://localhost:8000 ...
echo [start] Dashboard: http://localhost:8000/ui
echo [start] Docs:      http://localhost:8000/docs
echo [start] Press Ctrl+C to stop.
echo.

".venv\Scripts\python.exe" -m uvicorn api.main:app --port 8000 --reload
