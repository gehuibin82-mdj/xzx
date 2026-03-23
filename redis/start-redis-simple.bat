@echo off
cd /d "%~dp0"
redis-server.exe redis.windows-service.conf
