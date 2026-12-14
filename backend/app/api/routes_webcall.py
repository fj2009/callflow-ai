import asyncio
import base64
import io
import json
import wave
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from langchain_core.messages import AIMessage, HumanMessage
from sqlalchemy import select

from app.agent.graph import build_agent
from app.core.config import get_settings
from app.core.events import emit
from app.db.models import Call, Customer, Message
from app.db.session import SessionLocal
from app.rag.store import retrieve_context
from app.services.tts import synthesize

router = APIRouter()


def _wav_from_pcm16(pcm: bytes, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm)
    return buf.getvalue()


async def _stt_from_wav(wav_bytes: bytes) -> str:
    settings = get_settings()
    if not settings.openai_api_key:
        return ""
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    f = io.BytesIO(wav_bytes)
    f.name = "audio.wav"
    tr = await client.audio.transcriptions.create(model=settings.openai_stt_model, file=f, language="es")
    return (tr.text or "").strip()


@router.websocket("/ws/webcall")
async def webcall(ws: WebSocket):
    """Llamada desde el navegador: audio PCM16 -> STT -> LangGraph -> TTS -> audio."""
    await ws.accept()
    settings = get_settings()
    call_id = f"web_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    from_number = "web-browser"
    audio_buf = bytearray()
    speaking = asyncio.Lock()

    async def send_json(obj):
        await ws.send_text(json.dumps(obj, ensure_ascii=False))

    async with SessionLocal() as db:
        db.add(Call(id=call_id, twilio_call_sid=call_id, from_number=from_number, to_number="web", status="active"))
        await db.commit()
    await emit("call.started", call_id, {"from": from_number, "to": "web", "channel": "web"})
    await send_json({"type": "started", "call_id": call_id})

    greeting = f"Hola, gracias por contactar con {settings.business_name}. Soy {settings.agent_name}. En que puedo ayudarte hoy?"
    await send_json({"type": "assistant_text", "text": greeting})
    async with SessionLocal() as db:
        db.add(Message(call_id=call_id, role="assistant", content=greeting, meta={"stage": "saludo"}))
        await db.commit()
    # TTS del saludo
    audio_bytes, mime = await synthesize(greeting)
    if audio_bytes:
        await send_json({"type": "assistant_audio", "mime": mime, "audio_b64": base64.b64encode(audio_bytes).decode("ascii")})

    state = {"call_id": call_id, "caller_number": from_number, "messages": [AIMessage(content=greeting)],
             "stage": "saludo", "intent": "", "customer": {}, "context_docs": [], "pending_transfer": False, "should_hangup": False}

    async def handle_turn(text: str):
        nonlocal state
        text = text.strip()
        if not text:
            return
        await emit("call.transcript", call_id, {"role": "user", "text": text})
        await send_json({"type": "user_text", "text": text})
        async with SessionLocal() as db:
            db.add(Message(call_id=call_id, role="user", content=text))
            await db.commit()
            context = await retrieve_context(db, text)
            graph = build_agent(db, call_id, from_number)
            state["messages"] = (state.get("messages") or []) + [HumanMessage(content=text)]
            state["last_user_text"] = text
            state["context_docs"] = context
            result = await graph.ainvoke(state)
            state.update(result)
        reply = (state.get("last_agent_text") or "").strip() or "No te he entendido bien, puedes repetirmelo?"
        await emit("call.transcript", call_id, {"role": "assistant", "text": reply, "stage": state.get("stage")})
        await send_json({"type": "assistant_text", "text": reply, "stage": state.get("stage"), "intent": state.get("intent")})
        async with SessionLocal() as db:
            db.add(Message(call_id=call_id, role="assistant", content=reply, meta={"stage": state.get("stage")}))
            call = await db.get(Call, call_id)
            if call:
                call.intent = state.get("intent") or call.intent
                call.outcome = state.get("outcome") or call.outcome
                if state.get("should_hangup") or state.get("pending_transfer"):
                    call.status = "completed" if state.get("should_hangup") else "transferred"
                    call.outcome = "resolved" if state.get("should_hangup") else "escalated"
                    call.ended_at = datetime.utcnow()
            await db.commit()
        audio_bytes, mime = await synthesize(reply)
        if audio_bytes:
            await send_json({"type": "assistant_audio", "mime": mime, "audio_b64": base64.b64encode(audio_bytes).decode("ascii")})
        if state.get("pending_transfer"):
            await send_json({"type": "transfer", "to": settings.transfer_number})
        if state.get("should_hangup") or state.get("pending_transfer"):
            await send_json({"type": "ended"})
            await emit("call.ended", call_id, {"status": "completed"})

    try:
        while True:
            msg = await ws.receive()
            if "text" in msg and msg["text"]:
                data = json.loads(msg["text"])
                kind = data.get("type")
                if kind == "text":
                    async with speaking:
                        await handle_turn(data.get("text", ""))
                elif kind == "audio_chunk":
                    # base64 pcm16 16k
                    audio_buf.extend(base64.b64decode(data.get("audio_b64", "")))
                elif kind == "audio_end":
                    if audio_buf:
                        wav = _wav_from_pcm16(bytes(audio_buf), int(data.get("sample_rate", 16000)))
                        audio_buf.clear()
                        text = await _stt_from_wav(wav)
                        if text:
                            async with speaking:
                                await handle_turn(text)
                        else:
                            await send_json({"type": "error", "message": "No pude transcribir audio (configura OPENAI_API_KEY para STT de navegador)."})
                elif kind == "end":
                    break
            elif "bytes" in msg and msg["bytes"]:
                audio_buf.extend(msg["bytes"])
    except WebSocketDisconnect:
        pass
    finally:
        async with SessionLocal() as db:
            call = await db.get(Call, call_id)
            if call and call.status == "active":
                call.status = "completed"; call.ended_at = datetime.utcnow(); call.outcome = call.outcome or "resolved"
                await db.commit()
        await emit("call.ended", call_id, {"status": "completed"})
