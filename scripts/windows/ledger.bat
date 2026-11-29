@echo off
REM Ledger launcher for Windows. First run creates a venv and installs `lgr`; every run starts the server.
REM Works from a git checkout (installs from the repo) or a release zip (installs the bundled wheel).
setlocal
cd /d "%~dp0"
set "APP=%LOCALAPPDATA%\Ledger\app"

if not exist "%APP%\Scripts\lgr.exe" (
    echo [setup] Creating virtual environment...
    where py >nul 2>nul && (py -3 -m venv "%APP%") || (python -m venv "%APP%")
    if errorlevel 1 (
        echo [ERROR] Could not create venv. Is Python 3.10+ installed and on PATH?
        pause & exit /b 1
    )
    set "SRC=..\.."
    for %%f in (ledger_recon-*.whl) do set "SRC=%%f"
    echo [setup] Installing Ledger...
    "%APP%\Scripts\python.exe" -m pip install -q --upgrade pip
    "%APP%\Scripts\python.exe" -m pip install -q "%SRC%"
    if errorlevel 1 (
        echo [ERROR] Install failed. Check your internet connection.
        pause & exit /b 1
    )
)

echo [ledger] To use the CLI from any terminal, add this folder to PATH:
echo          %APP%\Scripts
echo.
"%APP%\Scripts\lgr.exe" serve %*
