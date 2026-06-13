@echo off
chcp 65001 >nul
echo ========================================
echo   AI Team 多智能体运维系统
echo ========================================
echo.

cd /d "%~dp0ai_team"

python run.py %*
