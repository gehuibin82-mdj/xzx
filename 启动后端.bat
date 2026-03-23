@echo off
chcp 65001 >nul
title 小自习室 - 后端服务

echo ============================================================
echo    小自习室系统 - 启动后端服务
echo ============================================================
echo.

REM 获取脚本所在目录
set "SCRIPT_DIR=%~dp0"
REM 切换到backend目录
cd /d "%SCRIPT_DIR%backend"

echo 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo   [!] 未检测到Python，请先安装Python 3.8+
    echo.
    pause
    exit /b 1
)
echo   [√] Python已安装
echo.

echo 检查虚拟环境...
if exist venv\Scripts\activate.bat (
    echo   [√] 检测到虚拟环境，正在激活...
    call venv\Scripts\activate.bat
) else (
    echo   [!] 未检测到虚拟环境，使用系统Python
)

echo.
echo 检查依赖...
python -c "import fastapi" >nul 2>&1
if errorlevel 1 (
    echo   [!] 依赖未安装，正在安装...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo   [!] 依赖安装失败
        pause
        exit /b 1
    )
)
echo   [√] 依赖检查通过
echo.

echo 检查Redis连接...
python -c "import redis; redis.Redis(host='localhost', port=6379).ping()" >nul 2>&1
if errorlevel 1 (
    echo   [!] 警告: 无法连接到Redis服务
    echo   [!] 请先运行"启动Redis.bat"
    echo.
) else (
    echo   [√] Redis连接正常
)
echo.

echo ============================================================
echo 正在启动后端服务...
echo   - 服务地址: http://localhost:8002
echo   - API文档: http://localhost:8002/docs
echo.
echo 提示: 窗口关闭后服务将停止
echo 按 Ctrl+C 可以停止服务
echo ============================================================
echo.

python -m uvicorn main:app --host 0.0.0.0 --port 8002 --reload
if errorlevel 1 (
    echo.
    echo [!] 后端服务启动失败
    pause
    exit /b 1
)

echo.
echo 后端服务已停止
pause
