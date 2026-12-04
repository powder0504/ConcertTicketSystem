@echo off
setlocal
cd /d "%~dp0"

if not exist ".env" (
    echo Missing .env. Follow the MySQL setup steps in README.md.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Missing Python environment. Follow the setup steps in README.md.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" local_demo.py --engine mysql --port 5031
if errorlevel 1 (
    echo Startup failed. Check the message above.
    pause
    exit /b 1
)
