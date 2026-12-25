
@echo off
cd /d "%~dp0"

echo Starting FinPilot AI...

start "" http://127.0.0.1:8000

.\venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

pause
