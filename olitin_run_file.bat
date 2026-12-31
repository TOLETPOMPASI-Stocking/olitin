@echo off
setlocal
chcp 65001 >nul
title Olitin 0.5.5 - %~nx1
set "PYTHONPATH=%~dp0src;%PYTHONPATH%"
"%~dp0python\python.exe" -m olitin %*
echo.
pause
