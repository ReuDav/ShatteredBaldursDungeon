@echo off
REM Windows launcher. Run from the repository root: run.bat
cd /d "%~dp0"
python -m pip install --user -r requirements.txt >nul 2>&1
python main.py %*
