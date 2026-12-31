@echo off
setlocal EnableExtensions
call "%~dp0..\bin\_runtime.cmd"
set "MODE=%~1"
if "%MODE%"=="" set "MODE=start"
if /i "%MODE%"=="s2" goto s2
if /i "%MODE%"=="start" goto basic
if /i "%MODE%"=="liuwen" goto basic
echo usage: make-bot-message.cmd [start^|liuwen^|s2 ^<project^> ^<run-dir^> ^<store-dir^>] 1>&2
exit /b 2
:basic
call "%SKPK_ROOT%\bin\prepare-trial.cmd" --quiet >nul
if errorlevel 1 exit /b %errorlevel%
type "%~dp0bot-message-%MODE%.txt"
exit /b 0
:s2
if "%~4"=="" (
  echo usage: make-bot-message.cmd s2 ^<project^> ^<run-dir^> ^<store-dir^> 1>&2
  exit /b 2
)
call "%SKPK_ROOT%\bin\prepare-trial.cmd" --quiet >nul
if errorlevel 1 exit /b %errorlevel%
if not defined SKPK_PYTHON (
  echo amazon-skills-pack: the s2 command needs Python 3.8+ ^(amazon-skills-cli select^). 1>&2
  echo Install Python 3.8+ or use the Node read-only MCP server. 1>&2
  exit /b 127
)
%SKPK_PYTHON% -I -B "%SKPK_ROOT%\bin\amazon-skills-cli" select gou131-history-sif-s2 --project "%~2" --run-dir "%~3" --store-dir "%~4" >nul
if errorlevel 1 exit /b %errorlevel%
type "%~4\projects\%~2\handoff\bot-message.txt"
exit /b 0
