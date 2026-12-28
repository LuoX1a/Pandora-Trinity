@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Pandora Trinity - R15 RC1
call "tools\windows\ENSURE_DEV_ENV.bat" %*
if errorlevel 1 (
  echo [ERROR] No se ha podido validar el entorno de desarrollo.
  pause
  exit /b 1
)
exit /b 0
