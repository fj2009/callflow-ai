import json
from typing import Any
from redis import asyncio as aioredis
from app.core.config import get_settings

_redis: aioredis.Redis | None = None
_local: dict[str, str] = {}


async def get_redis() -> aioredis.Redis | None:
    global _redis
    if _redis is not None:
        return _redis
    settings = get_settings()
    try:
        client = aioredis.from_url(settings.redis_url, decode_responses=True)
        await client.ping()
        _redis = client
        return _redis
    except Exception:
        return None


async def set_session(call_id: str, data: dict[str, Any], ttl: int = 7200) -> None:
    payload = json.dumps(data, ensure_ascii=False, default=str)
    r = await get_redis()
    if r:
        await r.setex(f"call:{call_id}:session", ttl, payload)
    else:
        _local[f"call:{call_id}:session"] = payload


async def get_session(call_id: str) -> dict[str, Any] | None:
    r = await get_redis()
    raw = await r.get(f"call:{call_id}:session") if r else _local.get(f"call:{call_id}:session")
    return json.loads(raw) if raw else None


async def append_turn(call_id: str, turn: dict[str, Any]) -> None:
    session = await get_session(call_id) or {"call_id": call_id, "turns": [], "state": {}}
    session.setdefault("turns", []).append(turn)
    # mantener ventana corta en caliente
    session["turns"] = session["turns"][-40:]
    await set_session(call_id, session)
