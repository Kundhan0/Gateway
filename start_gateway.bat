@echo off
title Smart AI Gateway & Quota Manager
cd /d "%~dp0"

echo =======================================================
echo   Smart AI Gateway & Quota Manager
echo   Frontend + Backend on http://127.0.0.1:8000
echo =======================================================
echo.

python backend.py
pause
