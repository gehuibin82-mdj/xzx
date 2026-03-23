@echo off
chcp 65001 >nul
title 小自习室 - 完整启动

echo ============================================================
echo    小自习室系统 - 一键启动
echo ============================================================
echo.
echo 本脚本将依次启动:
echo   1. Redis服务
echo   2. 后端服务
echo   3. 前端服务
echo.
echo 注意: 需要新开终端窗口运行各个服务
echo ============================================================
echo.

REM 检查Redis是否已启动
tasklist /FI "IMAGENAME eq redis-server.exe" | find /I "redis-server.exe" >nul 2>&1
if errorlevel 1 (
    echo [1/3] 启动 Redis 服务...
    start "小自习室 - Redis" cmd /k "%~dp0启动Redis.bat"
    echo   [√] Redis服务启动中...
    echo.
    echo 等待Redis启动（5秒）...
    timeout /t 5 /nobreak >nul
) else (
    echo [1/3] Redis服务已在运行
)

echo.
echo [2/3] 启动后端服务...
start "小自习室 - 后端" cmd /k "%~dp0启动后端.bat"
echo   [√] 后端服务启动中...
echo.
echo 等待后端启动（10秒）...
timeout /t 10 /nobreak >nul

echo.
echo [3/3] 启动前端服务...
start "小自习室 - 前端" cmd /k "%~dp0启动前端.bat"
echo   [√] 前端服务启动中...
echo.

echo ============================================================
echo    系统启动完成！
echo ============================================================
echo.
echo 服务地址:
echo   - 前端: http://localhost:5173
echo   - 后端: http://localhost:8000
echo   - API文档: http://localhost:8000/docs
echo.
echo 默认账号:
echo   - 用户名: admin
echo   - 密码: Admin@123
echo.
echo 请在浏览器访问前端地址
echo ============================================================
echo.

REM 自动打开浏览器
timeout /t 3 /nobreak >nul
start http://localhost:5173

echo.
echo 系统运行中，关闭此窗口不会影响服务
echo 要停止服务，请关闭各个服务窗口
pause
