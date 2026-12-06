@echo off
title DocuMind AI Launcher
echo ============================================
echo   Starting DocuMind AI (Backend + Frontend)
echo ============================================

if not exist "%~dp0backend\.env" (
    copy "%~dp0.env.example" "%~dp0backend\.env" >nul
)

start "DocuMind Backend (Port 8001)" cmd /k "cd /d "%~dp0backend" && python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001"
start "DocuMind Frontend (Port 5173)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo Backend API:  http://localhost:8001/docs
echo Frontend UI:  http://localhost:5173
echo.
pause
