@echo off
chcp 65001 >nul
title 小自习室 - 后端服务(调试模式)

echo ============================================================
echo    小自习室系统 - 启动后端服务 (端口 8002)
echo ============================================================
echo.

cd /d "D:\xiaozixi\backend"

echo 检查Python环境...
venv\Scripts\python.exe --version
echo.

echo 启动后端服务...
echo   - 服务地址: http://localhost:8002
echo   - API文档: http://localhost:8002/docs
echo.
echo 提示: 窗口关闭后服务将停止
echo 按 Ctrl+C 可以停止服务
echo ============================================================
echo.

venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8002 --log-level info

echo.
echo 后端服务已停止
pause
