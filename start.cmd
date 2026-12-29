@echo off
setlocal
cd /d "%~dp0"
set "LAB_PY=.venv\Scripts\python.exe"
if not exist "%LAB_PY%" set "LAB_PY=C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1221-1159-0_26.1221.1159.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe"
if not exist "%LAB_PY%" set "LAB_PY=python"
set "LAB_GUI=%LAB_PY:python.exe=pythonw.exe%"
if "%LAB_PY%"=="python" set "LAB_GUI=pythonw"
if "%~1"=="" (
  start "" "%LAB_GUI%" "%~dp0desktop.py"
  exit /b
)
echo Moteus AI Lab - offline demo
"%LAB_PY%" run.py %*
if errorlevel 1 pause
