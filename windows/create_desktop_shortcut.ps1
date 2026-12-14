param(
    [switch]$BuildFirst
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Desktop = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $Desktop "Pitch Replay.lnk"

if ($BuildFirst) {
    & (Join-Path $PSScriptRoot "build_windows.ps1")
    if ($LASTEXITCODE -ne 0) {
        throw "No se pudo completar la compilación de Pitch Replay."
    }
}

$BundledExe = Join-Path $RepoRoot "dist\PitchReplay\PitchReplay.exe"
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\pythonw.exe"
$VenvPythonConsole = Join-Path $RepoRoot ".venv\Scripts\python.exe"

$Shell = New-Object -ComObject WScript.Shell
$Shortcut = $Shell.CreateShortcut($ShortcutPath)

if (Test-Path $BundledExe) {
    $Shortcut.TargetPath = $BundledExe
    $Shortcut.Arguments = ""
    $Shortcut.WorkingDirectory = Split-Path $BundledExe
    $Shortcut.IconLocation = "$BundledExe,0"
}
elseif (Test-Path $VenvPython) {
    $Shortcut.TargetPath = $VenvPython
    $Shortcut.Arguments = '-m pitch_replay.gui'
    $Shortcut.WorkingDirectory = $RepoRoot
    $Shortcut.IconLocation = "$VenvPython,0"
}
elseif (Test-Path $VenvPythonConsole) {
    $Shortcut.TargetPath = $VenvPythonConsole
    $Shortcut.Arguments = '-m pitch_replay.gui'
    $Shortcut.WorkingDirectory = $RepoRoot
}
else {
    throw @"
No se encuentra una instalación de Pitch Replay.
Primero ejecuta windows\build_windows.ps1 para crear el ejecutable,
o instala el proyecto en .venv y vuelve a ejecutar este script.
"@
}

$Shortcut.Description = "Abrir Pitch Replay - Análisis de fútbol"
$Shortcut.Save()

Write-Host ""
Write-Host "Acceso directo creado correctamente:"
Write-Host $ShortcutPath
Write-Host "Ya puedes abrir Pitch Replay desde el escritorio."
