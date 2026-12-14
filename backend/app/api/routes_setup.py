import re
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from twilio.rest import Client

from app.core.config import get_settings
from app.core.runtime_config import current, masked, save, status

router = APIRouter()


class SetupPayload(BaseModel):
    public_base_url: str = ""
    business_name: str = ""
    business_description: str = ""
    agent_name: str = ""
    transfer_number: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""
    openai_api_key: str = ""
    deepgram_api_key: str = ""
    elevenlabs_api_key: str = ""
    agent_voice_id: str = ""


class BuyNumberPayload(BaseModel):
    country_code: str = Field(default="ES", min_length=2, max_length=2)
    contains: str = ""
    area_code: str = ""


def _client() -> Client:
    s = get_settings()
    if not (s.twilio_account_sid and s.twilio_auth_token):
        raise HTTPException(400, "Configura TWILIO_ACCOUNT_SID y TWILIO_AUTH_TOKEN primero.")
    return Client(s.twilio_account_sid, s.twilio_auth_token)


def _normalize_e164(num: str) -> str:
    n = re.sub(r"[\s\-()]", "", (num or "").strip())
    if n and not n.startswith("+"):
        n = "+" + n
    return n


@router.get("/setup/status")
async def setup_status(request: Request):
    st = status()
    # si corre detras de ngrok/proxy, usa el host real como sugerencia
    base = str(request.base_url).rstrip("/")
    st["detected_base_url"] = base
    st["webhook_voice_detected"] = f"{base}/twilio/voice"
    return st


@router.get("/setup/config")
async def setup_config():
    return {"config": masked(), "status": status()}


@router.post("/setup/config")
async def setup_save(payload: SetupPayload, request: Request):
    data = payload.model_dump(exclude_none=True)
    for k in ("transfer_number", "twilio_phone_number"):
        if data.get(k):
            data[k] = _normalize_e164(data[k])
    if data.get("public_base_url"):
        data["public_base_url"] = data["public_base_url"].rstrip("/")
    elif not get_settings().public_base_url or "localhost" in get_settings().public_base_url:
        detected = str(request.base_url).rstrip("/")
        if detected and "localhost" not in detected and "127.0.0.1" not in detected:
            data["public_base_url"] = detected
    st = save(data)
    if st["has_twilio"] and st["has_number"] and st["public_base_url"] and "localhost" not in st["public_base_url"]:
        try:
            await _configure_webhooks()
            st = status()
            st["webhooks_configured"] = True
        except Exception as e:
            st["webhooks_configured"] = False
            st["webhooks_error"] = str(e)
    return {"ok": True, "status": st}


async def _configure_webhooks() -> None:
    s = get_settings()
    base = (s.public_base_url or "").rstrip("/")
    if not base or "localhost" in base or "127.0.0.1" in base:
        raise HTTPException(400, "Configura PUBLIC_BASE_URL con una URL publica (ngrok/cloudflare) antes de configurar webhooks.")
    client = _client()
    nums = client.incoming_phone_numbers.list(phone_number=s.twilio_phone_number, limit=1)
    if not nums:
        nums = [n for n in client.incoming_phone_numbers.list(limit=50) if n.phone_number == s.twilio_phone_number]
    if not nums:
        raise HTTPException(404, f"No encuentro el numero {s.twilio_phone_number} en tu cuenta Twilio.")
    nums[0].update(voice_url=f"{base}/twilio/voice", voice_method="POST", status_callback=f"{base}/twilio/status", status_callback_method="POST")


@router.post("/setup/configure-webhooks")
async def configure_webhooks():
    await _configure_webhooks()
    return {"ok": True, "status": status()}


@router.get("/setup/numbers")
async def list_numbers():
    client = _client()
    nums = client.incoming_phone_numbers.list(limit=20)
    return {"numbers": [{"sid": n.sid, "phone_number": n.phone_number, "friendly_name": n.friendly_name, "voice_url": n.voice_url} for n in nums]}


@router.get("/setup/available-numbers")
async def available_numbers(country: str = "ES", contains: str = "", area_code: str = ""):
    client = _client()
    kwargs = {"voice_enabled": True, "limit": 20}
    if contains:
        kwargs["contains"] = contains
    if area_code:
        kwargs["area_code"] = area_code
    avail = client.available_phone_numbers(country.upper()).local.list(**kwargs)
    return {"numbers": [{"phone_number": n.phone_number, "friendly_name": n.friendly_name, "locality": getattr(n, "locality", ""), "region": getattr(n, "region", "")} for n in avail]}


@router.post("/setup/buy-number")
async def buy_number(payload: BuyNumberPayload):
    """Compra el primer numero disponible que encaje y lo configura en un paso."""
    client = _client()
    kwargs = {"voice_enabled": True, "limit": 1}
    if payload.contains:
        kwargs["contains"] = payload.contains
    if payload.area_code:
        kwargs["area_code"] = payload.area_code
    avail = client.available_phone_numbers(payload.country_code.upper()).local.list(**kwargs)
    if not avail:
        raise HTTPException(404, "No hay numeros disponibles con ese filtro. Prueba otro patron.")
    chosen = avail[0].phone_number
    s = get_settings()
    base = s.public_base_url.rstrip("/")
    created = client.incoming_phone_numbers.create(
        phone_number=chosen,
        voice_url=f"{base}/twilio/voice",
        voice_method="POST",
        status_callback=f"{base}/twilio/status",
        status_callback_method="POST",
    )
    st = save({"twilio_phone_number": created.phone_number})
    st["purchased"] = created.phone_number
    st["webhooks_configured"] = True
    return {"ok": True, "status": st, "number": {"sid": created.sid, "phone_number": created.phone_number}}


@router.post("/setup/test")
async def setup_test():
    """Verifica credenciales Twilio y muestra el estado listo/no listo."""
    s = get_settings()
    out = {"twilio": None, "ready": False}
    if s.twilio_account_sid and s.twilio_auth_token:
        try:
            acc = _client().api.accounts(s.twilio_account_sid).fetch()
            out["twilio"] = {"ok": True, "account": acc.friendly_name, "status": acc.status}
        except Exception as e:
            out["twilio"] = {"ok": False, "error": str(e)}
    out.update(status())
    return out

class TestCallPayload(BaseModel):
    to_number: str = ""


@router.post("/setup/test-call")
async def test_call(payload: TestCallPayload):
    """Llama al movil del usuario desde el numero del agente para probar de punta a punta."""
    s = get_settings()
    to = _normalize_e164(payload.to_number or s.transfer_number)
    if not to:
        raise HTTPException(400, "Indica un numero de movil destino.")
    if not (s.twilio_account_sid and s.twilio_auth_token and s.twilio_phone_number):
        raise HTTPException(400, "Configura Twilio y el numero del agente primero.")
    if not s.public_base_url or "localhost" in s.public_base_url:
        raise HTTPException(400, "Configura PUBLIC_BASE_URL con tu URL publica (ngrok) para que Twilio pueda conectar.")
    client = _client()
    call = client.calls.create(
        to=to,
        from_=s.twilio_phone_number,
        url=f"{s.public_base_url.rstrip('/')}/twilio/voice",
        status_callback=f"{s.public_base_url.rstrip('/')}/twilio/status",
        status_callback_method="POST",
    )
    return {"ok": True, "call_sid": call.sid, "to": to, "from": s.twilio_phone_number}
