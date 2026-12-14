import base64
import httpx
from app.core.config import get_settings


async def synthesize(text: str) -> tuple[bytes, str]:
    """Devuelve (pcm16_16k_bytes, mime). Prioridad: ElevenLabs -> OpenAI TTS -> vacio."""
    settings = get_settings()
    if not text.strip():
        return b"", "audio/pcm"
    if settings.elevenlabs_api_key:
        try:
            return await _elevenlabs(text, settings), "audio/mpeg"
        except Exception:
            pass
    if settings.openai_api_key:
        try:
            return await _openai_tts(text, settings), "audio/mpeg"
        except Exception:
            pass
    return b"", "audio/pcm"


async def _elevenlabs(text: str, s) -> bytes:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{s.agent_voice_id}/stream"
    headers = {"xi-api-key": s.elevenlabs_api_key, "accept": "audio/mpeg"}
    payload = {
        "text": text,
        "model_id": s.elevenlabs_model_id,
        "voice_settings": {"stability": 0.4, "similarity_boost": 0.8, "style": 0.3, "use_speaker_boost": True},
    }
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(url, headers=headers, json=payload)
        r.raise_for_status()
        return r.content


async def _openai_tts(text: str, s) -> bytes:
    url = "https://api.openai.com/v1/audio/speech"
    headers = {"Authorization": f"Bearer {s.openai_api_key}"}
    payload = {"model": s.openai_tts_model, "voice": s.openai_tts_voice, "input": text, "response_format": "mp3"}
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(url, headers=headers, json=payload)
        r.raise_for_status()
        return r.content
