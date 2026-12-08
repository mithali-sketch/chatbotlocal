@echo off
title WhatsUp Kudla: Local Events & Cultural Discovery Portal
echo ==========================================================
echo Starting WhatsUp Kudla: Local Events & Cultural Discovery Portal
echo URL: http://localhost:8001
echo ==========================================================
cd /d "%~dp0"
if exist ".\venv\Scripts\python.exe" (
    .\venv\Scripts\python.exe main.py
) else (
    python main.py
)
pause
