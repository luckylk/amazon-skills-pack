@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -c "import sys; raise SystemExit(0 if sys.version_info>=(3,10) else 1)" 2>nul
  if %errorlevel%==0 (
    set "PY=py -3"
    goto :havepy
  )
)

where python >nul 2>nul
if %errorlevel%==0 (
  python -c "import sys; raise SystemExit(0 if sys.version_info>=(3,10) else 1)" 2>nul
  if %errorlevel%==0 (
    set "PY=python"
    goto :havepy
  )
)

echo 需要 Python 3.10+。请先安装 https://www.python.org/downloads/ 并勾选 Add python.exe to PATH
exit /b 1

:havepy
echo 使用：%PY%
%PY% -m venv .venv
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pip install -U pip
if errorlevel 1 exit /b 1
".venv\Scripts\pip.exe" install -r requirements.txt
if errorlevel 1 exit /b 1
".venv\Scripts\playwright.exe" install chromium
if errorlevel 1 exit /b 1

echo.
echo 安装完成。把下面这段追加到 %%USERPROFILE%%\.codex\config.toml，然后完全退出再开 Codex：
echo.
echo [mcp_servers.1688_scraper]
echo command = "%cd%\.venv\Scripts\python.exe"
echo args = ["%cd%\server.py"]
echo startup_timeout_sec = 60
echo.
pause
