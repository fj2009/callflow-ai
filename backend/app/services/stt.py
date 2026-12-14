import asyncio
import json
import os
from typing import AsyncGenerator, Callable, Awaitable
import websockets
from app.core.config import get_settings

# STT en streaming: Deepgram WebSocket (real). Fallback: buffer + OpenAI Whisper.

class DeepgramStreamingSTT:
    def __init__(self, on_final: Callable[[str], Awaitable[None]], on_partial: Callable[[str], Awaitable[None]] | None = None):
        self.settings = get_settings()
        self.on_final = on_final
        self.on_partial = on_partial
        self._ws = None
        self._recv_task: asyncio.Task | None = None
        self._closed = False

    async def connect(self) -> bool:
        if not self.settings.deepgram_api_key:
            return False
        params = (
            f"model={self.settings.deepgram_model}&language={self.settings.deepgram_language}"
            "&encoding=mulaw&sample_rate=8000&channels=1&punctuate=true&interim_results=true&endpointing=300&utterance_end_ms=1000"
        )
        url = f"wss://api.deepgram.com/v1/listen?{params}"
        headers = {"Authorization": f"Token {self.settings.deepgram_api_key}"}
        self._ws = await websockets.connect(url, additional_headers=headers, ping_interval=20, ping_timeout=20)
        self._recv_task = asyncio.create_task(self._recv_loop())
        return True

    async def _recv_loop(self):
        assert self._ws
        try:
            async for msg in self._ws:
                data = json.loads(msg)
                if data.get("type") == "UtteranceEnd":
                    continue
                channel = (data.get("channel") or {}).get("alternatives") or [{}]
                alt = channel[0]
                transcript = (alt.get("transcript") or "").strip()
                if not transcript:
                    continue
                if data.get("is_final"):
                    await self.on_final(transcript)
                elif self.on_partial:
                    await self.on_partial(transcript)
        except Exception:
            if not self._closed:
                return

    async def send_audio(self, mulaw_bytes: bytes) -> None:
        if self._ws and not self._closed:
            await self._ws.send(mulaw_bytes)

    async def close(self) -> None:
        self._closed = True
        if self._ws:
            try:
                await self._ws.send(json.dumps({"type": "CloseStream"}))
                await self._ws.close()
            except Exception:
                pass
        if self._recv_task:
            self._recv_task.cancel()


async def transcribe_buffer_openai(mulaw_8k: bytes) -> str:
    """Fallback no-streaming: convierte buffer mulaw a wav y transcribe con OpenAI."""
    import audioop, io, wave
    from openai import AsyncOpenAI
    settings = get_settings()
    if not settings.openai_api_key or not mulaw_8k:
        return ""
    pcm = audioop.ulaw2lin(mulaw_8k, 2)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(8000); wf.writeframes(pcm)
    buf.name = "audio.wav"; buf.seek(0)
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    tr = await client.audio.transcriptions.create(model=settings.openai_stt_model, file=buf, language="es")
    return (tr.text or "").strip()
