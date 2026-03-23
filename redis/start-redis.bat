@echo off
cd /d "%~dp0"
echo ============================================
echo  Redis服务器启动脚本
echo ============================================
echo.

:: 启动Redis服务器
echo 正在启动Redis服务器...
redis-server.exe redis.windows.conf

echo.
echo Redis服务器已停止
echo 按任意键退出...
pause >nul
