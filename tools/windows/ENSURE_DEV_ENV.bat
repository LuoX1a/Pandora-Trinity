@echo off
setlocal EnableExtensions
cd /d "%~dp0..\.."
set "PYTHONDONTWRITEBYTECODE=1"
set "BOOT=%LOCALAPPDATA%\Python\pythoncore-3.11-64\python.exe"
if exist "%BOOT%" goto start
set "BOOT=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if exist "%BOOT%" goto start
if defined PANDORA_DEV_PYTHON set "BOOT=%PANDORA_DEV_PYTHON%"
if exist "%BOOT%" goto start
py -3.11 -c "import sys" >nul 2>nul
if errorlevel 1 goto fallback
py -3.11 -B tools\shared_runtime.py %*
exit /b %errorlevel%
:fallback
set "BOOT=python"
:start
"%BOOT%" -B tools\shared_runtime.py %*
exit /b %errorlevel%
