@echo off
title 小自习-启动

echo.
echo ==============================================
echo   Xiao Zixi - Start
echo ==============================================
echo.

start "backend" cmd /c "cd /d d:\xiaozixi\scripts\start && python start_backend.py"

start "frontend" cmd /c "cd /d d:\xiaozixi\frontend && call C:\Users\Administrator\.workbuddy\binaries\node\versions\22.22.2\npx.cmd vite --host 0.0.0.0 --port 5173"

echo.
echo   Backend  : http://localhost:8002
echo   Frontend : http://localhost:5173
echo.
echo   Close backend/frontend windows to stop.
echo ==============================================
echo.
pause
