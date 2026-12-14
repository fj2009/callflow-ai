from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.db.models import Call, Message, ToolCallLog

router = APIRouter()


@router.get("/calls")
async def list_calls(limit: int = 50, db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Call).order_by(desc(Call.started_at)).limit(limit))).scalars().all()
    return [
        {"id": c.id, "twilio_call_sid": c.twilio_call_sid, "from_number": c.from_number, "to_number": c.to_number,
         "status": c.status, "started_at": c.started_at, "ended_at": c.ended_at, "intent": c.intent,
         "outcome": c.outcome, "sentiment": c.sentiment, "summary": c.summary}
        for c in rows
    ]


@router.get("/calls/{call_id}")
async def get_call(call_id: str, db: AsyncSession = Depends(get_db)):
    call = await db.get(Call, call_id)
    if not call:
        raise HTTPException(404, "Llamada no encontrada")
    msgs = (await db.execute(select(Message).where(Message.call_id == call_id).order_by(Message.created_at))).scalars().all()
    tools = (await db.execute(select(ToolCallLog).where(ToolCallLog.call_id == call_id).order_by(ToolCallLog.created_at))).scalars().all()
    return {
        "call": {"id": call.id, "twilio_call_sid": call.twilio_call_sid, "from_number": call.from_number, "to_number": call.to_number,
                 "status": call.status, "started_at": call.started_at, "ended_at": call.ended_at, "intent": call.intent,
                 "outcome": call.outcome, "sentiment": call.sentiment, "summary": call.summary},
        "messages": [{"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at, "meta": m.meta} for m in msgs],
        "tool_calls": [{"id": t.id, "name": t.name, "arguments": t.arguments, "result": t.result, "status": t.status,
                        "latency_ms": t.latency_ms, "created_at": t.created_at} for t in tools],
    }
