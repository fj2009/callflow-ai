import os
import sys
from pathlib import Path
from typing import Any
from app.core.config import get_settings

# Campos editables desde el panel de setup
EDITABLE = [
    "public_base_url", "business_name", "business_description", "agent_name", "agent_voice_id",
    "transfer_number", "twilio_account_sid", "twilio_auth_token", "twilio_phone_number",
    "openai_api_key", "openai_model", "deepgram_api_key", "elevenlabs_api_key",
]

def _base_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]

ENV_PATH = _base_dir() / ".env"


def current() -> dict[str, Any]:
    s = get_settings()
    return {k: getattr(s, k) for k in EDITABLE}


def masked() -> dict[str, Any]:
    out = current()
    for k in list(out.keys()):
        v = str(out[k] or "")
        if any(s in k for s in ["key", "token", "sid"]) and len(v) > 8:
            out[k] = v[:4] + "..." + v[-4:]
    return out


def status() -> dict[str, Any]:
    s = get_settings()
    number = (s.twilio_phone_number or "").strip()
    mobile = (s.transfer_number or "").strip()
    return {
        "ready": bool(s.twilio_account_sid and s.twilio_auth_token and number and s.openai_api_key),
        "has_twilio": bool(s.twilio_account_sid and s.twilio_auth_token),
        "has_number": bool(number),
        "has_mobile": bool(mobile),
        "has_openai": bool(s.openai_api_key),
        "has_deepgram": bool(s.deepgram_api_key),
        "has_elevenlabs": bool(s.elevenlabs_api_key),
        "public_base_url": s.public_base_url,
        "agent_number": number,
        "mobile_number": mobile,
        "webhook_voice": f"{s.public_base_url.rstrip('/')}/twilio/voice",
        "webhook_status": f"{s.public_base_url.rstrip('/')}/twilio/status",
    }


def save(updates: dict[str, Any]) -> dict[str, Any]:
    """Guarda en .env y actualiza entorno del proceso (efecto inmediato)."""
    updates = {k: str(v).strip() for k, v in updates.items() if k in EDITABLE}
    existing: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text().splitlines():
            if not line or line.strip().startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            existing[k.strip()] = v
    existing.update(updates)
    lines = []
    # preserva comentarios basicos reescribiendo claves conocidas
    seen = set()
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text().splitlines():
            if line.strip().startswith("#") or not line.strip() or "=" not in line:
                lines.append(line); continue
            k = line.split("=", 1)[0].strip()
            if k in existing:
                lines.append(f"{k}={existing[k]}"); seen.add(k)
            else:
                lines.append(line)
    for k, v in existing.items():
        if k not in seen:
            lines.append(f"{k}={v}")
    ENV_PATH.write_text("\n".join(lines) + "\n")
    for k, v in updates.items():
        os.environ[k.upper()] = v
    get_settings.cache_clear()
    return status()
