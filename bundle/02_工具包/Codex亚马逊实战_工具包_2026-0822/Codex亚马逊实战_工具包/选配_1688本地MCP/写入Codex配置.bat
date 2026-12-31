@echo off
chcp 65001 >nul
rem ============================================================
rem  1688 本地 MCP · 收尾脚本（把 1688_scraper 追加进 Codex 配置）
rem  双击运行即可；如果提示权限不足，右键「以管理员身份运行」
rem ============================================================

set "CFG=%USERPROFILE%\.codex\config.toml"
set "SELF=%~dp0"

if not exist "%CFG%" (
  echo [错误] 找不到 %CFG%
  pause & exit /b 1
)

findstr /C:"1688_scraper" "%CFG%" >nul 2>nul
if %errorlevel%==0 (
  echo config.toml 已经配置过 1688_scraper，无需重复添加。
  pause & exit /b 0
)

echo 正在追加 1688_scraper 配置...
>>"%CFG%" echo.
>>"%CFG%" echo [mcp_servers.1688_scraper]
>>"%CFG%" echo command = '%SELF%.venv\Scripts\python.exe'
>>"%CFG%" echo args = ['%SELF%server.py']
>>"%CFG%" echo startup_timeout_sec = 60

if %errorlevel%==0 (
  echo.
  echo [完成] 已追加。现在请【完全退出 Codex 再重新打开】，
  echo        工具面板应出现 1688_scraper：ping / login_1688 / get_offer / download_media
) else (
  echo [失败] 写入被拒绝，请右键本文件「以管理员身份运行」。
)
pause
