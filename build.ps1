# Construye ejecutable autocontenido (Windows PowerShell).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
Write-Host "==> Frontend"
Set-Location frontend
if (Test-Path package-lock.json) { npm ci } else { npm install }
npm run build
Set-Location ..
Write-Host "==> Backend venv + PyInstaller"
Set-Location backend
if (!(Test-Path .venv-build)) { python -m venv .venv-build }
.\.venv-build\Scripts\pip install --upgrade pip | Out-Null
.\.venv-build\Scripts\pip install -r requirements-build.txt
.\.venv-build\Scripts\pyinstaller --clean --noconfirm callflow.spec
Set-Location ..
Write-Host "==> Listo: backend\dist\callflow-ai.exe"
