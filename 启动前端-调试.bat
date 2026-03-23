@echo off
chcp 65001 >nul
title 小自习室 - 前端服务(调试模式)

echo ============================================================
echo    小自习室系统 - 启动前端服务
echo ============================================================
echo.

cd /d "D:\xiaozixi\frontend"

echo 检查Node.js...
node --version
echo.

echo 检查依赖...
if not exist node_modules (
    echo   [!] 未检测到依赖，正在安装...
    call npm install
    if errorlevel 1 (
        echo   [!] 依赖安装失败
        pause
        exit /b 1
    )
    echo   [OK] 依赖安装完成
) else (
    echo   [OK] 依赖已安装
)
echo.

echo 启动前端服务...
echo   - 服务地址: http://localhost:5173
echo.
echo 提示: 窗口关闭后服务将停止
echo 按 Ctrl+C 可以停止服务
echo ============================================================
echo.

call npm run dev

echo.
echo 前端服务已停止
pause
