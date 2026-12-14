$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "No se encuentra uv. Instálalo desde https://docs.astral.sh/uv/getting-started/installation/ y vuelve a ejecutar este script."
}

uv venv --python 3.12
$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "No se ha podido crear el entorno virtual de Windows en .venv."
}

uv pip install --python $Python -e . pyinstaller
$PyInstaller = Join-Path $RepoRoot ".venv\Scripts\pyinstaller.exe"
& $PyInstaller --noconfirm --clean --name PitchReplay --console `
    --paths (Join-Path $RepoRoot "src") `
    --collect-all pygame `
    --collect-all skia `
    --collect-all kloppy `
    --collect-all pyarrow `
    --collect-all imageio_ffmpeg `
    (Join-Path $PSScriptRoot "build_entrypoint.py")
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller ha terminado con el código $LASTEXITCODE."
}

Write-Host "\nBuild completada. Ejecutable: $RepoRoot\dist\PitchReplay\PitchReplay.exe"
Write-Host "Prueba primero: .\dist\PitchReplay\PitchReplay.exe demo --offline"
