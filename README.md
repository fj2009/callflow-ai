<div align="center">

# CallFlow AI

### Agente de voz con IA para call centers que atiende, resuelve y vende — 24/7

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-orquestaci%C3%B3n-1C3C3C)](https://github.com/langchain-ai/langgraph)
[![Twilio](https://img.shields.io/badge/Twilio-Media%20Streams-F22F46?logo=twilio&logoColor=white)](https://www.twilio.com/)
[![React](https://img.shields.io/badge/React-dashboard-61DAFB?logo=react&logoColor=0b0d10)](https://react.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-7ee787.svg)](LICENSE)

**CallFlow AI** es un agente de voz telefónico que contesta llamadas reales, mantiene conversaciones naturales, consulta tu catálogo/CRM, ejecuta acciones de negocio y escala a un humano cuando hace falta. Incluye un dashboard de supervisión en tiempo real.

[Arquitectura](#-arquitectura) · [Funciones](#-funciones) · [Dashboard](#-dashboard) · [Instalación](#-instalación-rápida) · [Twilio](#-conectar-twilio-real) · [API](#-api)

</div>

---

## Puesta en marcha en 2 minutos

Solo necesitas **tu móvil** y **un número de teléfono** (Twilio). El panel de *Puesta en marcha* te guía:

1. Indica el nombre de tu negocio y **tu móvil** (para escalar y pruebas).
2. Pega las claves (OpenAI + Twilio; Deepgram/ElevenLabs opcionales).
3. Pon tu **número Twilio** y tu URL pública (ngrok) — los webhooks se configuran solos.
4. (Opcional) **Compra un número** desde el propio panel y queda conectado automáticamente.
5. Pulsa **“Llamarme ahora”** y el agente te llama al móvil para la prueba de punta a punta.

<img src="docs/screenshots/setup.png" alt="Puesta en marcha" width="100%" />
<sub><b>Puesta en marcha</b> — configura móvil + número y deja el agente operativo.</sub>

## Vista general

| Capa | Tecnología | Rol |
|---|---|---|
| Telefonía | **Twilio Media Streams** | Llamadas entrantes y audio bidireccional en tiempo real (mulaw 8 kHz) |
| Voz → texto | **Deepgram** (streaming) | Transcripción en vivo con puntuación y detección de fin de turno |
| Cerebro | **LangGraph + OpenAI** | Grafo de conversación con estados, memoria y function calling |
| Texto → voz | **ElevenLabs / OpenAI TTS** | Respuesta de voz natural y de baja latencia |
| Datos | **PostgreSQL + pgvector / SQLite** | Llamadas, mensajes, tool calls, clientes, productos y RAG |
| Sesión | **Redis** (fallback en memoria) | Contexto caliente por llamada |
| Dashboard | **React + Vite + Motion** | Setup guiado + supervisión en vivo, traza y analítica (SSE) |

## Dashboard

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/live-calls.png" alt="Llamadas en vivo" /><br/><sub><b>Llamadas en vivo</b> — transcripción en tiempo real y tool calls del agente</sub></td>
    <td width="50%"><img src="docs/screenshots/agent-trace.png" alt="Traza del agente" /><br/><sub><b>Traza del agente</b> — estado, intención y línea de tiempo de eventos</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/screenshots/analytics.png" alt="Analítica" /><br/><sub><b>Analítica</b> — volumen, resolución, escalado e intenciones detectadas</sub></td>
  </tr>
</table>

## Funciones

### Agente de voz (telefónico)
- **Atención en tiempo real**: contesta llamadas entrantes por Twilio y conversa por voz con streaming bidireccional.
- **Conversación natural**: tono amable, profesional y persuasivo (sin agresividad), con respuestas cortas pensadas para voz.
- **Comprensión de intención**: detecta saludo, consulta de precio/stock, intención de compra, soporte o queja.
- **Flujo con estados** (LangGraph): `saludo → descubrimiento → resolución → oferta → cierre / transferencia / fin`.
- **RAG sobre negocio**: recupera contexto de catálogo y FAQs (envíos, devoluciones, garantía, horarios, pago) antes de responder.
- **Memoria de sesión**: mantiene el historial de la llamada en Redis y lo persiste en base de datos.
- **Escalado a humano**: transfiere la llamada cuando el cliente lo pide, hay una queja grave o el caso no se puede resolver con seguridad.
- **Cierre automático**: despide y cuelga cuando la conversación termina; genera resumen de la llamada.
- **Degradación elegante**: si falta una clave (STT/TTS/LLM), el sistema cae a fallback local en vez de romper la llamada.

### Herramientas de negocio (function calling)
| Tool | Qué hace |
|---|---|
| `consultar_catalogo` | Busca productos por nombre, categoría o SKU y devuelve precio, stock y descripción |
| `consultar_crm` | Identifica al cliente por teléfono/nombre y recupera su historial y tier |
| `actualizar_crm` | Crea/actualiza el cliente y registra interés, etapa y notas de la llamada |
| `enviar_sms` | Envía SMS real de confirmación/enlace por Twilio (o modo simulado sin credenciales) |
| `transferir_a_humano` | Deriva la llamada a un operador con el motivo registrado |

### Dashboard de supervisión
- **Llamadas en vivo**: lista de llamadas activas, estado, intención y transcripción en tiempo real.
- **Traza del agente**: línea de tiempo de eventos (inicio, transcripción, cambio de estado, tool calls, transferencia, fin).
- **Tool calls visibles**: argumentos, resultado, latencia y estado de cada herramienta (componente `Tool Call Card` de [affectui](https://github.com/flohoeller/affectui), MIT, vendorizado).
- **Analítica**: volumen, resueltas, escaladas, activas e intenciones detectadas.
- **Historial**: registro completo de llamadas con resumen y outcome.
- **Tiempo real por SSE**: el backend emite eventos y el dashboard se actualiza sin recargar.

### API y operación
- **Setup guiado** (`/api/setup/*`): guarda config en `.env` en caliente, prueba credenciales Twilio, configura webhooks, lista/compra números y lanza una llamada de prueba a tu móvil.
- Webhook Twilio (`/twilio/voice`) + stream WebSocket (`/ws/twilio`) para audio bidireccional.
- **Simulador sin teléfono** (`/api/sim/start` + `/api/sim/message`) para probar el grafo y el dashboard sin Twilio.
- **Llamada web** (`/ws/webcall`) para probar por navegador (STT OpenAI).
- Logging completo por llamada: transcripción, herramientas, tiempos y resumen.

## Arquitectura

```mermaid
flowchart LR
    A[Cliente llama] --> B[Twilio\nMedia Streams]
    B <--> |mulaw 8k WS| C[FastAPI /ws/twilio]
    C --> D[Deepgram STT\nstreaming]
    D --> E[LangGraph\nclassify → respond → tools → finalize]
    E <--> F[(Postgres/SQLite\n+ Redis)]
    E <--> G[Tools\ncatálogo · CRM · SMS · transfer]
    E <--> H[RAG\nFAQs + productos]
    E --> I[ElevenLabs / OpenAI TTS]
    I --> C
    C --> J[SSE /api/events]
    J --> K[Dashboard React]
```

### Grafo de conversación

```mermaid
stateDiagram-v2
    [*] --> classify
    classify --> respond
    respond --> tools: tool_calls
    respond --> finalize: respuesta directa
    tools --> after_tools
    after_tools --> tools: más tools
    after_tools --> finalize
    finalize --> [*]
```

**Estado por llamada:** mensajes, etapa, intención, sentimiento, cliente, contexto RAG, transferencia pendiente y outcome.

## Estructura del proyecto

```text
callflow-ai/
├── backend/
│   ├── app/
│   │   ├── api/            # REST, webhooks Twilio, SSE y simulador
│   │   ├── agent/          # Grafo LangGraph, estado y prompt de ventas
│   │   ├── core/           # Configuración y bus de eventos
│   │   ├── db/             # Modelos, sesión y seed (catálogo/clientes demo)
│   │   ├── integrations/   # TwiML y conversión de audio mulaw
│   │   ├── rag/            # Recuperación de contexto (FAQs + productos)
│   │   ├── services/       # STT, TTS, sesión de llamada, Redis
│   │   └── tools/          # Tools de negocio (catálogo/CRM/SMS/transfer)
│   └── requirements.txt
├── frontend/               # Vite + React + TypeScript
│   └── src/components/ui/  # affectui (MIT) vendorizado: tool-call-card, thinking-loader
├── docs/                   # Arquitectura y capturas
├── docker-compose.yml      # Postgres+pgvector (5436) + Redis (6380)
├── .env.example
└── arrancar.sh
```

## Instalación rápida

### Requisitos
- Python 3.11+ y Node 20+
- `ffmpeg` (convierte TTS mp3 → mulaw para Twilio)
- Docker *(opcional, para Postgres/Redis; por defecto usa SQLite)*

### 1. Clonar y configurar

```bash
git clone https://github.com/fj2009/callflow-ai.git
cd callflow-ai
cp .env.example .env
```

### 2. Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 3. Frontend

```bash
cd ../frontend
npm install
```

### 4. Ejecutar

**Opción A — Ejecutable (recomendado, sin instalar nada):** descarga el binario de [Releases](https://github.com/fj2009/callflow-ai/releases) (`callflow-ai-linux-x64` o `callflow-ai-windows-x64.exe`), ponlo en una carpeta junto a `.env.example` (renombrado a `.env` si quieres) y ejecútalo. Abre el navegador en `http://localhost:8010` y ve a **“Puesta en marcha”**.

```bash
# Linux
chmod +x ./callflow-ai-linux-x64
./callflow-ai-linux-x64
# Windows (PowerShell)
.\callflow-ai-windows-x64.exe
```

**Opción B — Desde código (dev):**
```bash
# opcional: base de datos y redis reales
docker compose up -d

# terminal 1 — backend
cd backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8010 --reload

# terminal 2 — dashboard
cd frontend && npm run dev
```

- Dashboard dev: http://localhost:5173 · Ejecutable/API: http://localhost:8010

### Generar el ejecutable
```bash
# Linux
./build.sh
# Windows (PowerShell)
./build.ps1
```
Genera `backend/dist/callflow-ai` (o `.exe`) con el frontend embebido, sin depender de GitHub Actions ni de tokens: se compila localmente con `build.sh` / `build.ps1`. El paquete Linux ya publicado está en [Releases](https://github.com/fj2009/callflow-ai/releases).

## Conectar Twilio (real)

1. Expón el backend: `ngrok http 8010` y define `PUBLIC_BASE_URL=https://<tu-subdominio>.ngrok-free.app` en `.env`.
2. En la consola de Twilio, en tu número de voz configura:
   - **A CALL COMES IN** → Webhook `POST` `https://<tu-subdominio>.ngrok-free.app/twilio/voice`
   - **Status callback** *(opcional)* → `POST https://<tu-subdominio>.ngrok-free.app/twilio/status`
3. Rellena las claves en `.env` (`TWILIO_*`, `OPENAI_*`, `DEEPGRAM_*`, `ELEVENLABS_*`).
4. Llama a tu número Twilio: el agente atenderá, consultará herramientas y responderá por voz.

> Twilio exige `wss://` en producción; `ngrok` lo proporciona automáticamente.

## Probar sin teléfono (simulador)

Permite ejercitar el grafo, las tools, la persistencia y el dashboard sin Twilio:

```bash
# iniciar llamada simulada
curl -s -X POST http://localhost:8010/api/sim/start \
  -H 'content-type: application/json' \
  -d '{"from_number":"+34600111222"}'

# enviar un mensaje (usa el call_id devuelto)
curl -s -X POST http://localhost:8010/api/sim/message \
  -H 'content-type: application/json' \
  -d '{"call_id":"<CALL_ID>","text":"Hola, cuanto cuesta el NovaPhone X y teneis stock?"}'
```

La conversación y las tool calls aparecerán en el dashboard en tiempo real.

## Configuración

Variables principales (`.env.example`): 

| Variable | Descripción |
|---|---|
| `BUSINESS_NAME` / `AGENT_NAME` | Nombre del negocio y del agente |
| `BUSINESS_DESCRIPTION` | Contexto del negocio para el prompt |
| `TRANSFER_NUMBER` | Número destino para escalado humano |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | LLM (y fallback STT/TTS) |
| `DEEPGRAM_API_KEY` | STT en streaming |
| `ELEVENLABS_API_KEY` / `AGENT_VOICE_ID` | TTS de voz natural |
| `TWILIO_*` | Cuenta, token y número para telefonía/SMS real |
| `PUBLIC_BASE_URL` | URL pública (ngrok) para el webhook/stream |
| `REDIS_URL` / `DATABASE_URL` | Sesión y persistencia (SQLite fallback por defecto) |

## API

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/health` | Estado del servicio |
| `GET` | `/api/config` | Configuración pública (flags de integraciones) |
| `GET/POST` | `/api/setup/config` | Leer/guardar configuración (persiste en `.env`, aplica en caliente) |
| `GET` | `/api/setup/status` | Estado de readiness (Twilio/número/móvil/LLM) |
| `POST` | `/api/setup/test` | Verifica credenciales Twilio |
| `POST` | `/api/setup/configure-webhooks` | Configura webhooks voice/status en el número Twilio |
| `GET` | `/api/setup/available-numbers` | Busca números disponibles por país/patrón |
| `POST` | `/api/setup/buy-number` | Compra un número y lo configura automáticamente |
| `POST` | `/api/setup/test-call` | Llama a tu móvil para prueba end-to-end |
| `POST` | `/twilio/voice` | Webhook de entrada Twilio (devuelve TwiML) |
| `WS` | `/ws/twilio` | Media stream bidireccional de audio |
| `POST` | `/twilio/status` | Callback de estado de llamada |
| `GET` | `/api/calls` | Listado de llamadas |
| `GET` | `/api/calls/{id}` | Detalle: mensajes + tool calls |
| `GET` | `/api/events` | Stream SSE en tiempo real (`?call_id=` opcional) |
| `POST` | `/api/sim/start` | Inicia llamada simulada |
| `POST` | `/api/sim/message` | Envía mensaje a llamada simulada |
| `WS` | `/ws/webcall` | Llamada desde navegador (audio/texto) |

## Seguridad y producción

- Validar firma de Twilio (`TWILIO_VALIDATE_SIGNATURE=true`) y servir siempre tras HTTPS/WSS.
- Autenticar el dashboard y proteger los endpoints de lectura.
- Redactar PII en logs y aplicar política de retención/grabación según normativa.
- Sustituir el bus de eventos en memoria por Redis PubSub para múltiples workers.
- Para menor latencia extremo a extremo, intercambiar el pipeline por **OpenAI Realtime API** (STT+LLM+TTS en un solo socket).

## Licencia

Distribuido bajo licencia **MIT**. Ver [`LICENSE`](LICENSE).

Los componentes de UI `tool-call-card` y `thinking-loader` están vendorizados desde [affectui](https://github.com/flohoeller/affectui) (MIT).
