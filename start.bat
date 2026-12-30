@echo off
title AirPilot - Hand Gesture Laptop Control
echo ===================================================
echo   AirPilot - Starting Backend and Frontend...
echo   Frontend: http://localhost:5173
echo   Backend:  http://127.0.0.1:8000
echo   Emergency Stop: Ctrl + Alt + Q
echo ===================================================
echo.

cd /d "%~dp0"

if not exist "backend\.venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment not found at backend\.venv
    echo Please create it and run: backend\.venv\Scripts\pip install -r backend\requirements.txt
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo [INFO] Installing frontend dependencies...
    call npm --prefix frontend install
)

node scripts\dev.mjs
pause
