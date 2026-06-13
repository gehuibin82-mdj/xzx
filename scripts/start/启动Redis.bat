@echo off
chcp 65001 >nul
title 小自习室 - Redis服务

echo ============================================================
echo    小自习室系统 - 启动 Redis 服务
echo ============================================================
echo.

REM 切换到redis目录
cd /d "%~dp0redis"

echo 检查Redis配置...
if exist redis.windows.conf (
    echo   [√] 找到配置文件: redis.windows.conf
) else (
    echo   [!] 未找到配置文件，使用默认配置
    echo.
)

echo.
echo 正在启动 Redis...
echo   - 配置文件: redis.windows.conf
echo   - 日志输出: 控制台
echo.
echo 提示: 窗口关闭后Redis服务将停止
echo 按 Ctrl+C 可以停止服务
echo ============================================================
echo.

redis-server.exe redis.windows.conf

pause
