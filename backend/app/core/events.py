import asyncio
import json
from collections import defaultdict
from typing import Any, AsyncGenerator

# Bus de eventos en memoria por llamada (MVP). Se puede sustituir por Redis PubSub.
_subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)
_global: list[asyncio.Queue] = []


def _publish(queue_list: list[asyncio.Queue], event: dict[str, Any]) -> None:
    for q in list(queue_list):
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass


async def emit(event_type: str, call_id: str | None, payload: dict[str, Any]) -> None:
    event = {"type": event_type, "call_id": call_id, "payload": payload}
    if call_id:
        _publish(_subscribers.get(call_id, []), event)
    _publish(_global, event)


async def subscribe(call_id: str | None = None) -> AsyncGenerator[dict[str, Any], None]:
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    if call_id:
        _subscribers[call_id].append(q)
    else:
        _global.append(q)
    try:
        # keepalive inicial
        yield {"type": "connected", "call_id": call_id, "payload": {}}
        while True:
            event = await q.get()
            yield event
    finally:
        if call_id and q in _subscribers.get(call_id, []):
            _subscribers[call_id].remove(q)
        if q in _global:
            _global.remove(q)


def sse_format(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
