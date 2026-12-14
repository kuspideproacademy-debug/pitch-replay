param(
    [switch]$IncludeExtraction
)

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

if ($IncludeExtraction) {
    uv pip install --python $Python -e ".[extract]" pyinstaller
} else {
    uv pip install --python $Python -e . pyinstaller
}

$PyInstaller = Join-Path $RepoRoot ".venv\Scripts\pyinstaller.exe"
$PyInstallerArgs = @(
    "--noconfirm", "--clean", "--name", "PitchReplay", "--windowed",
    "--paths", (Join-Path $RepoRoot "src"),
    "--collect-all", "pygame",
    "--collect-all", "skia",
    "--collect-all", "kloppy",
    "--collect-all", "pyarrow",
    "--collect-all", "imageio_ffmpeg"
)
if ($IncludeExtraction) {
    $PyInstallerArgs += @(
        "--collect-all", "cv2",
        "--collect-all", "torch",
        "--collect-all", "rfdetr",
        "--collect-all", "supervision"
    )
}
$PyInstallerArgs += (Join-Path $PSScriptRoot "gui_entrypoint.py")
& $PyInstaller @PyInstallerArgs
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller ha terminado con el código $LASTEXITCODE."
}

Write-Host "Build completada. Ejecutable: $RepoRoot\dist\PitchReplay\PitchReplay.exe"
Write-Host "Abre el ejecutable para iniciar Pitch Replay."
