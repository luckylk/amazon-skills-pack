@echo off
rem Shared runtime probe for amazon-skills-pack .cmd wrappers (ASCII only).
set "SKPK_ROOT="
set "SKPK_NODE="
set "SKPK_PYTHON="
for %%I in ("%~dp0..") do set "SKPK_ROOT=%%~fI"
where node >nul 2>nul
if errorlevel 1 goto check_py
node -e "process.exit(Number(process.versions.node.split('.')[0])>=12?0:1)" >nul 2>nul
if errorlevel 1 goto check_py
set "SKPK_NODE=node"
:check_py
where py >nul 2>nul
if errorlevel 1 goto check_python
py -3 -c "import sys; sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul
if errorlevel 1 goto check_python
set "SKPK_PYTHON=py -3"
exit /b 0
:check_python
where python >nul 2>nul
if errorlevel 1 goto check_python3
python -c "import sys; sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul
if errorlevel 1 goto check_python3
set "SKPK_PYTHON=python"
exit /b 0
:check_python3
where python3 >nul 2>nul
if errorlevel 1 exit /b 0
python3 -c "import sys; sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul
if errorlevel 1 exit /b 0
set "SKPK_PYTHON=python3"
exit /b 0
