@echo off
REM Ledger launcher for Windows. First run creates a venv and installs `lgr`; every run starts the server.
REM Works from a git checkout (installs from the repo) or a release zip (installs the bundled wheel).
REM NOTE: no variables are set and used inside the same ( ) block - cmd expands %VAR% when the block is parsed.
setlocal
cd /d "%~dp0"
set "APP=%LOCALAPPDATA%\Ledger\app"
set "SRC=..\.."
for %%f in (ledger_recon-*.whl) do set "SRC=%%f"

if exist "%APP%\Scripts\lgr.exe" goto run

echo [setup] Creating virtual environment in %APP% ...
where py >nul 2>nul
if errorlevel 1 goto trypython
py -3 -m venv "%APP%"
goto venvdone
:trypython
python -m venv "%APP%"
:venvdone
if errorlevel 1 goto novenv

echo [setup] Installing Ledger from %SRC% ...
"%APP%\Scripts\python.exe" -m pip install -q --upgrade pip
"%APP%\Scripts\python.exe" -m pip install -q "%SRC%"
if errorlevel 1 goto noinstall
if not exist "%APP%\Scripts\lgr.exe" goto noinstall
goto run

:novenv
echo [ERROR] Could not create the virtual environment. Is Python 3.10+ installed and on PATH?
pause
exit /b 1

:noinstall
echo [ERROR] Install failed. Check your internet connection and the messages above.
pause
exit /b 1

:run
echo [ledger] To use the CLI from any terminal, add this folder to PATH:
echo          %APP%\Scripts
echo.
"%APP%\Scripts\lgr.exe" serve %*
