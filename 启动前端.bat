@echo off
chcp 65001 >nul
title 小自习室 - 前端服务

echo ============================================================
echo    小自习室系统 - 启动前端服务
echo ============================================================
echo.

REM 获取脚本所在目录并切换到frontend
cd /d "%~dp0frontend"

echo 当前目录: %CD%
echo.

echo [1/3] 检查Node.js环境...
node --version >nul 2>&1
if errorlevel 1 (
    echo   [X] 未检测到Node.js，请先安装Node.js 20+
    echo   下载地址: https://nodejs.org/
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('node --version') do echo   [OK] Node.js %%v
echo.

echo [2/3] 检查依赖...
if not exist node_modules (
    echo   依赖未安装，正在执行 npm install ...
    echo   首次安装可能需要几分钟，请耐心等待...
    echo.
    call npm install
    if errorlevel 1 (
        echo.
        echo   [X] npm install 失败
        echo   请尝试手动执行:
        echo     cd /d %~dp0frontend
        echo     npm install
        echo.
        pause
        exit /b 1
    )
    echo.
    echo   [OK] 依赖安装成功
) else (
    echo   [OK] 依赖已就绪
)
echo.

echo [3/3] 启动前端开发服务器...
echo.
echo ============================================================
echo   前端地址: http://localhost:5173
echo   按 Ctrl+C 停止服务
echo ============================================================
echo.

call npm run dev

echo.
echo 前端服务已停止
pause
