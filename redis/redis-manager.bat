@echo off
cd /d "%~dp0"
echo ============================================
echo  Redis管理工具
echo ============================================
echo.

:: 检查Redis是否正在运行
:checkStatus
echo 检查Redis状态...
for /f "tokens=*" %%i in ('powershell -Command "try { $c = Test-NetConnection -ComputerName localhost -Port 6379; if ($c.TcpTestSucceeded) { 'RUNNING' } else { 'STOPPED' } } catch { 'ERROR' }" 2^>nul') do (
    set "status=%%i"
)

echo 当前状态: %status%
echo.

:: 显示菜单
:menu
echo 请选择操作:
echo 1. 启动Redis
echo 2. 停止Redis
echo 3. 重启Redis
echo 4. 检查状态
echo 5. 退出
echo.
set /p choice="输入选项 (1-5): "

if "%choice%"=="1" goto startRedis
if "%choice%"=="2" goto stopRedis
if "%choice%"=="3" goto restartRedis
if "%choice%"=="4" goto checkStatus
if "%choice%"=="5" goto end
echo 无效选项，请重新输入
echo.
goto menu

:: 启动Redis
:startRedis
echo.
echo 正在启动Redis...
start "Redis Server" redis-server.exe redis.windows-service.conf
timeout /t 3 /nobreak >nul
goto checkStatus

:: 停止Redis
:stopRedis
echo.
echo 正在停止Redis...
taskkill /F /IM redis-server.exe 2>nul
timeout /t 3 /nobreak >nul
goto checkStatus

:: 重启Redis
:restartRedis
echo.
echo 正在重启Redis...
call :stopRedis
timeout /t 2 /nobreak >nul
call :startRedis
goto checkStatus

:end
echo.
echo 按任意键退出...
pause >nul
exit
