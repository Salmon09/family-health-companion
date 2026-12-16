@echo off
REM Double-click to start Family Health Companion. Close this window to stop it.
cd /d %~dp0backend
echo Loading demo patients...
.venv\Scripts\python.exe -m app.seed_demo
echo.
echo Starting the app. Chrome will open in a few seconds - press Reload if it shows an error.
start "" cmd /c "timeout /t 4 >nul & start http://localhost:8000"
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
pause
