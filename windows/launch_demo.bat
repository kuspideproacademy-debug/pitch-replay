@echo off
setlocal
set "APP=%~dp0..\.venv\Scripts\pitch-replay.exe"
if not exist "%APP%" (
  echo No se encuentra Pitch Replay instalado en .venv.
  echo Ejecuta primero windows\build_windows.ps1 o sigue windows\README.md.
  pause
  exit /b 1
)
"%APP%" demo --offline
if errorlevel 1 pause
