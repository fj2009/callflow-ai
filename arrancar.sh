#!/usr/bin/env bash
# CallFlow AI · arranque local (backend + frontend dev)
# Uso: ./arrancar.sh start|stop|status|backend|frontend
set -euo pipefail
cd "$(dirname "$0")"
HOST="${APP_HOST:-127.0.0.1}"
PORT="${APP_PORT:-8010}"
BPID=".backend.pid"
FPID=".frontend.pid"
BLOG=".backend.log"
FLOG=".frontend.log"

case "${1:-start}" in
  backend)
    [ -x backend/.venv/bin/uvicorn ] || { echo "Falta venv. Ejecuta: cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"; exit 1; }
    if [ -f "$BPID" ] && kill -0 "$(cat "$BPID")" 2>/dev/null; then echo "Backend ya en marcha ($(cat "$BPID"))"; exit 0; fi
    cd backend && ../backend/.venv/bin/uvicorn app.main:app --host "$HOST" --port "$PORT" --reload > "../$BLOG" 2>&1 & echo $! > "../$BPID"
    echo "Backend: http://$HOST:$PORT  (pid $(cat "$BPID"))"
    ;;
  frontend)
    if [ -f "$FPID" ] && kill -0 "$(cat "$FPID")" 2>/dev/null; then echo "Frontend ya en marcha ($(cat "$FPID"))"; exit 0; fi
    command -v npm >/dev/null || { echo "npm no encontrado"; exit 1; }
    [ -d frontend/node_modules ] || (cd frontend && npm install)
    cd frontend && npm run dev > "../$FLOG" 2>&1 & echo $! > "../$FPID"
    echo "Frontend: http://localhost:5173  (pid $(cat "$FPID"))"
    ;;
  start)
    $0 backend; $0 frontend
    echo "Dashboard: http://localhost:5173"
    ;;
  stop)
    for f in "$BPID" "$FPID"; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null || true; rm -f "$f"; done
    echo "Detenido."
    ;;
  status)
    for n in backend frontend; do p=".$n.pid"; [ -f "$p" ] && kill -0 "$(cat "$p")" 2>/dev/null && echo "$n: up ($(cat "$p"))" || echo "$n: down"; done
    ;;
  *)
    echo "Uso: ./arrancar.sh start|stop|status|backend|frontend"; exit 1;;
esac
