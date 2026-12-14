# Arquitectura CallFlow AI

## Flujo de llamada real (Twilio)
1. PSTN -> Twilio number.
2. Twilio `POST /twilio/voice` -> TwiML `<Connect><Stream url="wss://.../ws/twilio"/>`.
3. Twilio abre WS y envía `connected`, `start` (callSid, from), `media` (payload base64 mulaw/8k), `stop`.
4. `CallSession`:
   - registra `calls` en DB, carga cliente CRM, recupera contexto RAG.
   - abre Deepgram STT WS (mulaw 8k). Cada `is_final` -> turno.
   - turno: guarda mensaje user -> `graph.ainvoke` (classify/respond/tools/finalize) -> guarda respuesta -> TTS -> frames mulaw 20ms -> `media` a Twilio.
   - transfer: actualiza llamada Twilio via REST `<Dial>`. hangup: actualiza a `completed`.
5. Eventos (`emit`) -> SSE `/api/events` -> dashboard.

## Grafo LangGraph
```mermaid
stateDiagram-v2
  [*] --> classify
  classify --> respond
  respond --> tools: tool_calls
  respond --> finalize: respuesta directa
  tools --> after_tools
  after_tools --> tools: mas tools
  after_tools --> finalize
  finalize --> [*]
```
Estado (`CallState`): messages (add_messages), stage, intent, sentiment, customer, context_docs, pending_transfer, should_hangup, outcome.

## Tools
- `consultar_catalogo(query,categoria,sku)`: SQL LIKE sobre productos.
- `consultar_crm(telefono,nombre)`: lookup cliente.
- `actualizar_crm(...)`: upsert cliente + nota de interes/etapa.
- `enviar_sms(telefono,mensaje)`: Twilio SMS real o simulación log.
- `transferir_a_humano(motivo)`: marca transferencia y emite evento.

## Datos
- Postgres/pgvector (docker 5436) o SQLite fallback (`USE_SQLITE_FALLBACK=true`).
- Redis (6380) para sesión caliente; fallback memoria proceso.

## Dashboard
- Vite+React+TS, SSE para tiempo real.
- Componentes affectui (MIT, vendored): `ToolCallCard`, `ThinkingLoader`.
- Motion para transiciones de vista; estilos oscuros propios.
- Vistas: Live Calls, Agent Trace, Analytics, Historial.
