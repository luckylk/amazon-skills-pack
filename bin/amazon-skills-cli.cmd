@echo off
setlocal EnableExtensions
call "%~dp0_runtime.cmd"
if defined SKPK_PYTHON goto use_python
if defined SKPK_NODE goto use_node
echo amazon-skills-pack: Node.js 12+ or Python 3.8+ not found. 1>&2
exit /b 127
:use_python
%SKPK_PYTHON% -I -B "%SKPK_ROOT%\bin\amazon-skills-cli" %*
exit /b %errorlevel%
:use_node
node "%SKPK_ROOT%\bin\amazon-skills-cli.js" %*
exit /b %errorlevel%
