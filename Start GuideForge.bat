@echo off
set PYTHONUTF8=1
cd /d "%~dp0"
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Run scripts\setup_windows.ps1 first, then double-click this file again.
  pause
  exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -m guideforge.launcher
if errorlevel 1 (
  pause
  exit /b 1
)
