@echo off
chcp 65001 >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0check_install.ps1"
if errorlevel 1 (
  echo.
  echo [ERROR] check_install.ps1 failed to run.
  echo Send this screen to the host.
  echo.
)
pause
