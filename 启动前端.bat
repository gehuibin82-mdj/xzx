@echo off
title xiaozixi-frontend

set NODE_DIR=C:\Users\Administrator\.workbuddy\binaries\node\versions\22.22.2
set PATH=%NODE_DIR%;%PATH%

echo ================================
echo   Xiaozixi Frontend Start
echo ================================
echo.

cd /d "d:\xiaozixi\frontend"

if not exist "d:\xiaozixi\frontend" (
    echo [ERROR] Frontend directory not found!
    pause
    exit /b 1
)

if not exist "%NODE_DIR%\npx.cmd" (
    echo [ERROR] Node not found at %NODE_DIR%
    pause
    exit /b 1
)

echo [1/2] Node: %NODE_DIR%
echo [2/2] Starting Vite dev server ...
echo.
echo   Local: http://localhost:5173
echo.
echo   Close this window to stop.
echo ================================
echo.

call "%NODE_DIR%\npx.cmd" vite --host 0.0.0.0 --port 5173

pause
