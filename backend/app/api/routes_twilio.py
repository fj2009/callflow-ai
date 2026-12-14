import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import PlainTextResponse

from app.core.config import get_settings
from app.core.events import emit
from app.integrations.twilio_voice import twiml_stream
from app.services.call_session import CallSession

router = APIRouter()


@router.post("/twilio/voice", response_class=PlainTextResponse)
async def twilio_voice(request: Request):
    """Webhook de Twilio: devuelve TwiML que abre un Media Stream hacia /ws/twilio."""
    settings = get_settings()
    form = await request.form()
    call_sid = form.get("CallSid", "")
    from_number = form.get("From", "")
    to_number = form.get("To", "")
    base = settings.public_base_url.replace("https://", "wss://").replace("http://", "ws://")
    ws_url = f"{base}/ws/twilio?call_sid={call_sid}&from={from_number}&to={to_number}"
    await emit("call.incoming", call_sid, {"from": from_number, "to": to_number})
    return PlainTextResponse(twiml_stream(ws_url), media_type="application/xml")


@router.post("/twilio/status")
async def twilio_status(request: Request):
    form = await request.form()
    call_sid = form.get("CallSid", "")
    status = form.get("CallStatus", "")
    await emit("call.twilio_status", call_sid, {"status": status, "raw": dict(form)})
    return {"ok": True}


@router.websocket("/ws/twilio")
async def twilio_media_stream(ws: WebSocket):
    await ws.accept()
    session = CallSession(ws)
    try:
        await session.run()
    except WebSocketDisconnect:
        pass
    except Exception as e:
        await emit("call.error", session.call_id or None, {"error": str(e)})
