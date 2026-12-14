@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0create_desktop_shortcut.ps1"
if errorlevel 1 (
  echo.
  echo No se pudo crear el acceso directo.
  pause
  exit /b 1
)
echo.
pause
