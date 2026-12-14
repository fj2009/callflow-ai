#!/usr/bin/env bash
# Construye ejecutable autocontenido (Linux). En Windows usar build.ps1.
set -euo pipefail
cd "$(dirname "$0")"
echo "==> Frontend"
cd frontend
npm ci 2>/dev/null || npm install
npm run build
cd ..
echo "==> Backend venv + PyInstaller"
cd backend
PYBIN=python3
for p in python3.13 python3.12 python3.11 python3; do command -v $p >/dev/null 2>&1 && PYBIN=$p && break; done
$PYBIN -m venv .venv-build 2>/dev/null || true
.venv-build/bin/pip install --upgrade pip >/dev/null
.venv-build/bin/pip install -r requirements-build.txt
.venv-build/bin/pyinstaller --clean --noconfirm callflow.spec
cd ..
echo "==> Listo: backend/dist/callflow-ai"
