import asyncio
import base64
import json
import time
from datetime import datetime
from fastapi import WebSocket
from langchain_core.messages import HumanMessage
from sqlalchemy import select

from app.agent.graph import build_agent
from app.core.config import get_settings
from app.core.events import emit
from app.db.session import SessionLocal
from app.db.models import Call, Message, Customer
from app.rag.store import retrieve_context
from app.services.redis_store import set_session, append_turn
from app.services.stt import DeepgramStreamingSTT, transcribe_buffer_openai
from app.services.tts import synthesize


class CallSession:
    """Orquesta una llamada Twilio Media Stream: STT -> LangGraph -> TTS -> Twilio."""

    def __init__(self, websocket: WebSocket):
        self.ws = websocket
        self.settings = get_settings()
        self.call_id = ""
        self.stream_sid = ""
        self.call_sid = ""
        self.from_number = ""
        self.to_number = ""
        self._stt: DeepgramStreamingSTT | None = None
        self._audio_buffer = bytearray()  # fallback buffer
        self._speaking = asyncio.Lock()
        self._closed = False
        self._graph = None
        self._state: dict = {}

    async def run(self) -> None:
        async for raw in self.ws.iter_text():
            msg = json.loads(raw)
            event = msg.get("event")
            if event == "connected":
                continue
            elif event == "start":
                await self._on_start(msg["start"])
            elif event == "media":
                await self._on_media(msg["media"])
            elif event == "stop":
                await self._on_stop()
                break

    async def _on_start(self, start: dict) -> None:
        self.stream_sid = start.get("streamSid", "")
        self.call_sid = start.get("callSid", "")
        self.call_id = self.call_sid or f"call_{int(time.time())}"
        custom = start.get("customParameters") or {}
        self.from_number = custom.get("from") or start.get("from") or ""
        self.to_number = custom.get("to") or start.get("to") or ""

        async with SessionLocal() as db:
            db.add(Call(id=self.call_id, twilio_call_sid=self.call_sid or self.call_id, from_number=self.from_number, to_number=self.to_number, status="active"))
            await db.commit()
            # contexto cliente
            customer = None
            if self.from_number:
                row = (await db.execute(select(Customer).where(Customer.phone == self.from_number).limit(1))).scalars().first()
                if row:
                    customer = {"nombre": row.name, "telefono": row.phone, "tier": row.tier, "notas": row.notes}
            context = await retrieve_context(db, "saludo bienvenida productos")
            self._graph = build_agent(db, self.call_id, self.from_number)
            self._state = {
                "call_id": self.call_id,
                "caller_number": self.from_number,
                "language": self.settings.business_language,
                "business_name": self.settings.business_name,
                "messages": [],
                "stage": "saludo",
                "intent": "",
                "sentiment": "neutral",
                "customer": customer or {},
                "context_docs": context,
                "tool_events": [],
                "pending_transfer": False,
                "should_hangup": False,
            }

        await set_session(self.call_id, {"state": "active", "from": self.from_number, "started_at": datetime.utcnow().isoformat()})
        await emit("call.started", self.call_id, {"from": self.from_number, "to": self.to_number, "stream_sid": self.stream_sid})

        # STT streaming
        self._stt = DeepgramStreamingSTT(on_final=self._on_transcript_final, on_partial=self._on_transcript_partial)
        ok = await self._stt.connect()
        await emit("call.stt", self.call_id, {"provider": "deepgram" if ok else "openai-buffer", "connected": ok})

        # saludo inicial
        greeting = f"Hola, gracias por llamar a {self.settings.business_name}. Soy {self.settings.agent_name}. En que puedo ayudarte hoy?"
        await self._speak(greeting, stage="saludo")
        async with SessionLocal() as db:
            db.add(Message(call_id=self.call_id, role="assistant", content=greeting, meta={"stage": "saludo"}))
            await db.commit()
        await append_turn(self.call_id, {"role": "assistant", "content": greeting})

    async def _on_media(self, media: dict) -> None:
        payload = media.get("payload")
        if not payload:
            return
        chunk = base64.b64decode(payload)
        if self._stt and self._stt._ws:
            await self._stt.send_audio(chunk)
        else:
            self._audio_buffer.extend(chunk)
            # fallback: cada ~3s de audio (24000 bytes mulaw 8k) transcribimos
            if len(self._audio_buffer) >= 24000:
                buf = bytes(self._audio_buffer); self._audio_buffer.clear()
                text = await transcribe_buffer_openai(buf)
                if text:
                    await self._on_transcript_final(text)

    async def _on_transcript_partial(self, text: str) -> None:
        await emit("call.partial", self.call_id, {"text": text})

    async def _on_transcript_final(self, text: str) -> None:
        text = text.strip()
        if not text or self._closed:
            return
        await emit("call.transcript", self.call_id, {"role": "user", "text": text})
        async with SessionLocal() as db:
            db.add(Message(call_id=self.call_id, role="user", content=text))
            await db.commit()
        await append_turn(self.call_id, {"role": "user", "content": text})

        # RAG contextual por turno
        async with SessionLocal() as db:
            self._state["context_docs"] = await retrieve_context(db, text)
            # reconstruir graph con db de este turno
            graph = build_agent(db, self.call_id, self.from_number)
            self._state["messages"] = (self._state.get("messages") or []) + [HumanMessage(content=text)]
            self._state["last_user_text"] = text
            result = await graph.ainvoke(self._state)
            self._state.update(result)

        reply = (self._state.get("last_agent_text") or "").strip()
        if not reply:
            # extraer ultimo AIMessage
            for m in reversed(self._state.get("messages") or []):
                if getattr(m, "type", "") == "ai" and isinstance(m.content, str) and m.content.strip():
                    reply = m.content.strip(); break
        if not reply:
            reply = "Perdona, no te he entendido bien. Puedes repetirmelo?"

        await emit("call.transcript", self.call_id, {"role": "assistant", "text": reply, "stage": self._state.get("stage")})
        async with SessionLocal() as db:
            db.add(Message(call_id=self.call_id, role="assistant", content=reply, meta={"stage": self._state.get("stage"), "intent": self._state.get("intent")}))
            # actualizar estado call
            call = await db.get(Call, self.call_id)
            if call:
                call.intent = self._state.get("intent") or call.intent
                call.outcome = self._state.get("outcome") or call.outcome
            await db.commit()
        await append_turn(self.call_id, {"role": "assistant", "content": reply})

        if self._state.get("pending_transfer"):
            await self._speak(reply)
            await self._transfer()
            return
        await self._speak(reply, stage=self._state.get("stage"))
        if self._state.get("should_hangup"):
            await self._hangup()

    async def _speak(self, text: str, stage: str | None = None) -> None:
        if self._closed:
            return
        async with self._speaking:
            await emit("call.speaking", self.call_id, {"text": text, "stage": stage})
            audio_bytes, mime = await synthesize(text)
            if not audio_bytes:
                # sin TTS configurado: no rompemos la llamada; el front ve el texto
                await emit("call.tts_skipped", self.call_id, {"reason": "no_tts_provider_or_error", "text": text})
                return
            # Si llega mp3 (ElevenLabs/OpenAI), lo enviamos como audio no-mulaw no es soportado por Twilio stream directamente.
            # Para MVP real con Twilio <Stream> saliente se requiere mulaw 8k. Convertimos via ffmpeg si existe; si no, fallback.
            mulaw = await _to_mulaw(audio_bytes, mime)
            if not mulaw:
                await emit("call.tts_skipped", self.call_id, {"reason": "mp3_to_mulaw_failed_install_ffmpeg", "text": text})
                return
            for frame in [mulaw[i:i+160] for i in range(0, len(mulaw), 160)]:  # 20ms mulaw 8k
                if self._closed:
                    break
                payload = base64.b64encode(frame).decode("ascii")
                await self.ws.send_text(json.dumps({"event": "media", "streamSid": self.stream_sid, "media": {"payload": payload}}))
                await asyncio.sleep(0.02)
            await self.ws.send_text(json.dumps({"event": "mark", "streamSid": self.stream_sid, "mark": {"name": f"spoken-{int(time.time()*1000)}"}}))

    async def _transfer(self) -> None:
        await emit("call.transfer", self.call_id, {"to": self.settings.transfer_number})
        # la transferencia real se ejecuta por REST update; marcamos y cerramos stream
        try:
            from twilio.rest import Client
            if self.settings.twilio_account_sid and self.settings.twilio_auth_token and self.call_sid:
                client = Client(self.settings.twilio_account_sid, self.settings.twilio_auth_token)
                twiml = f"<Response><Say language='es-ES'>Le paso con un agente humano. Un momento.</Say><Dial>{self.settings.transfer_number}</Dial></Response>"
                client.calls(self.call_sid).update(twiml=twiml)
        except Exception as e:
            await emit("call.error", self.call_id, {"where": "transfer", "error": str(e)})
        await self._mark_ended("transferred")

    async def _hangup(self) -> None:
        try:
            from twilio.rest import Client
            if self.settings.twilio_account_sid and self.settings.twilio_auth_token and self.call_sid:
                client = Client(self.settings.twilio_account_sid, self.settings.twilio_auth_token)
                client.calls(self.call_sid).update(status="completed")
        except Exception:
            pass
        await self._mark_ended("completed")

    async def _mark_ended(self, status: str) -> None:
        self._closed = True
        async with SessionLocal() as db:
            call = await db.get(Call, self.call_id)
            if call:
                call.status = status
                call.ended_at = datetime.utcnow()
                call.outcome = call.outcome or ("escalated" if status == "transferred" else "resolved")
                # resumen simple
                msgs = (await db.execute(select(Message).where(Message.call_id == self.call_id).order_by(Message.created_at))).scalars().all()
                call.summary = _quick_summary([m.content for m in msgs if m.role in ("user", "assistant")])
                await db.commit()
        await emit("call.ended", self.call_id, {"status": status})
        if self._stt:
            await self._stt.close()

    async def _on_stop(self) -> None:
        if not self._closed:
            await self._mark_ended("completed")


async def _to_mulaw(audio_bytes: bytes, mime: str) -> bytes:
    """Convierte mp3/wav a mulaw 8k mono usando ffmpeg (requerido para Twilio media)."""
    import shutil, subprocess, tempfile, os
    if mime == "audio/pcm":
        return audio_bytes
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return b""
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "in.mp3")
        dst = os.path.join(td, "out.raw")
        with open(src, "wb") as f: f.write(audio_bytes)
        cmd = [ffmpeg, "-y", "-i", src, "-ar", "8000", "-ac", "1", "-f", "mulaw", dst]
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        await proc.wait()
        if proc.returncode != 0 or not os.path.exists(dst):
            return b""
        return open(dst, "rb").read()


def _quick_summary(lines: list[str]) -> str:
    text = " ".join(lines)
    return (text[:500] + "…") if len(text) > 500 else text
