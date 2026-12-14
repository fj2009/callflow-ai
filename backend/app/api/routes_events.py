import asyncio
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from app.core.events import subscribe, sse_format

router = APIRouter()


@router.get("/events")
async def events(request: Request, call_id: str | None = None):
    async def gen():
        async for event in subscribe(call_id):
            if await request.is_disconnected():
                break
            yield sse_format(event)
            # respiro
            await asyncio.sleep(0)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
