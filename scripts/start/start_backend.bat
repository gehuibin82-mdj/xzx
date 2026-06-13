@echo off
title Xiaozixi Backend
echo Starting Xiaozixi Backend...
cd /d d:\xiaozixi\backend
echo Current directory: %CD%
echo.
echo Checking Redis...
netstat -ano | findstr "6379" >nul
if errorlevel 1 (
    echo Redis not running, starting...
    start "" d:\xiaozixi\redis\redis-server.exe d:\xiaozixi\redis\redis.windows-service.conf
    timeout /t 2 >nul
)
echo.
echo Starting backend...
echo.
echo =========================================
echo   Backend URL: http://localhost:8002
echo   API Docs:   http://localhost:8002/docs
echo   Press Ctrl+C to stop
echo =========================================
echo.
python -m uvicorn main:app --host 0.0.0.0 --port 8002 --reload
echo.
echo Backend stopped
pause
