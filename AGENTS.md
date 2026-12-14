# AGENTS.md · callflow-ai

Agente de voz para call center (Twilio + Deepgram STT + LangGraph + ElevenLabs/OpenAI TTS) con dashboard React en tiempo real.

## Estructura
- `backend/` FastAPI (Python). Entrypoint: `app.main:app`.
- `frontend/` Vite + React + TS. Dashboard con affectui (MIT vendored en `src/components/ui/`).
- `docs/ARQUITECTURA.md` flujo y decisiones.

## Arranque
```bash
cp .env.example .env
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cd ../frontend && npm install
# dev
cd ../backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8010 --reload
cd ../frontend && npm run dev  # :5173
```
O `./arrancar.sh start|stop|status`. DB opcional: `docker compose up -d` (Postgres 5436, Redis 6380); por defecto SQLite fallback.

## Verificación
- `python3 -m py_compile` sobre `backend/app/**/*.py`
- `cd frontend && npm run build` (requiere deps instaladas)

## Convenciones
- Docs/comentarios en castellano.
- Sin CI/lint/hooks.
- No commitear `.env`, `backend/.venv`, `frontend/node_modules`, `data/`.
- `affectui`: solo componentes MIT vendored (`tool-call-card`, `thinking-loader`); los Pro no se usan.
- Integración real: Twilio webhook `/twilio/voice`, stream WS `/ws/twilio`; requiere `PUBLIC_BASE_URL` pública (ngrok) y `ffmpeg` para TTS->mulaw.
