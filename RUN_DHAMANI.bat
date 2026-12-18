@echo off
setlocal
cd /d "%~dp0\backend"
where py >nul 2>nul || (echo Python Launcher not found. Install Python 3.12 first.& pause & exit /b 1)
if not exist .venv\Scripts\python.exe py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
if "%DHAMANI_SECRET_KEY%"=="" set DHAMANI_SECRET_KEY=CHANGE-THIS-BEFORE-ANY-ONLINE-USE
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
