import base64
import audioop
from twilio.twiml.voice_response import VoiceResponse, Connect, Stream


def twiml_stream(ws_url: str) -> str:
    """TwiML que conecta la llamada a nuestro WebSocket Media Stream."""
    vr = VoiceResponse()
    connect = Connect()
    stream = Stream(url=ws_url)
    # metadata opcional
    connect.append(stream)
    vr.append(connect)
    # fallback si el stream cierra
    vr.say("Gracias por llamar. Un agente le atendera en breve.", language="es-ES")
    return str(vr)


def twiml_transfer(say: str, target_number: str) -> str:
    vr = VoiceResponse()
    vr.say(say, language="es-ES", voice="Polly.Lucia")
    vr.dial(target_number)
    return str(vr)


def twiml_hangup(say: str) -> str:
    vr = VoiceResponse()
    vr.say(say, language="es-ES", voice="Polly.Lucia")
    vr.hangup()
    return str(vr)


# --- Audio helpers: Twilio usa mulaw 8k mono; TTS/STT suelen usar PCM16 ---

def mulaw_to_pcm16_8k(payload_b64: str) -> bytes:
    mulaw = base64.b64decode(payload_b64)
    return audioop.ulaw2lin(mulaw, 2)


def pcm16_to_mulaw_8k(pcm16: bytes, in_rate: int = 16000) -> str:
    if in_rate != 8000:
        pcm16, _ = audioop.ratecv(pcm16, 2, 1, in_rate, 8000, None)
    mulaw = audioop.lin2ulaw(pcm16, 2)
    return base64.b64encode(mulaw).decode("ascii")


def chunk_audio(data: bytes, frame_bytes: int = 320) -> list[bytes]:
    # 20ms de PCM16 8k mono = 320 bytes
    return [data[i:i + frame_bytes] for i in range(0, len(data), frame_bytes)]
