@echo off
setlocal
cd /d "%~dp0"
set "DB_ENGINE=sqlite"
set "SQLITE_PATH=%CD%\concert-demo.sqlite3"
set "APP_PORT=5030"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto failed
)
set "PYTHON=.venv\Scripts\python.exe"
"%PYTHON%" -c "import flask, pymysql, dotenv; import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if errorlevel 1 (
    "%PYTHON%" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
)
"%PYTHON%" local_demo.py --port %APP_PORT%
if errorlevel 1 goto failed
exit /b 0

:failed
echo Startup failed. Read the error above. Python 3.10+ and internet access for the first setup are required.
pause
exit /b 1
