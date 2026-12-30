@echo off
setlocal
title Olitin 0.5.3
set "PYTHONPATH=%~dp0src;%PYTHONPATH%"
"%~dp0python\python.exe" -m olitin %*
