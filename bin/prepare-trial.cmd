@echo off
setlocal EnableExtensions
call "%~dp0_runtime.cmd"
if defined SKPK_NODE goto use_node
if defined SKPK_PYTHON goto use_python
echo amazon-skills-pack: Node.js 12+ or Python 3.8+ not found. 1>&2
echo   Install Node.js 12+ (recommended) or Python 3.8+, then retry. 1>&2
exit /b 127
:use_node
node "%SKPK_ROOT%\bin\prepare_trial.js" %*
exit /b %errorlevel%
:use_python
%SKPK_PYTHON% -I -B "%SKPK_ROOT%\bin\prepare_trial.py" %*
exit /b %errorlevel%
