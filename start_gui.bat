@echo off
cd /d "%~dp0"

if not exist "credentials.json" (
    echo [Error] credentials.json not found
    pause
    exit /b 1
)

python gui.py

pause
