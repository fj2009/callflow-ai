import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_core.messages import HumanMessage, AIMessage

from app.db.session import get_db
from app.db.models import Call, Message, Customer
from app.core.events import emit
from app.agent.graph import build_agent
from app.rag.store import retrieve_context
from sqlalchemy import select

router = APIRouter()

class SimStart(BaseModel):
    from_number: str = "+34600000000"

class SimMessage(BaseModel):
    call_id: str
    text: str

@router.post("/sim/start")
async def sim_start(body: SimStart, db: AsyncSession = Depends(get_db)):
    """Crea una llamada simulada (sin Twilio) para probar el grafo + dashboard."""
    call_id = f"sim_{uuid.uuid4().hex[:10]}"
    db.add(Call(id=call_id, twilio_call_sid=call_id, from_number=body.from_number, to_number="local", status="active"))
    await db.commit()
    await emit("call.started", call_id, {"from": body.from_number, "to": "local", "simulated": True})
    greeting = "Hola, gracias por llamar a nuestra tienda. Soy Sofia. En que puedo ayudarte hoy?"
    db.add(Message(call_id=call_id, role="assistant", content=greeting, meta={"stage": "saludo"}))
    await db.commit()
    await emit("call.transcript", call_id, {"role": "assistant", "text": greeting, "stage": "saludo"})
    return {"call_id": call_id, "greeting": greeting}

@router.post("/sim/message")
async def sim_message(body: SimMessage, db: AsyncSession = Depends(get_db)):
    """Envia un mensaje de usuario a una llamada simulada y devuelve la respuesta del agente."""
    call = await db.get(Call, body.call_id)
    if not call:
        return {"error": "call_not_found"}
    await emit("call.transcript", body.call_id, {"role": "user", "text": body.text})
    db.add(Message(call_id=body.call_id, role="user", content=body.text))
    await db.commit()

    msgs = (await db.execute(select(Message).where(Message.call_id == body.call_id).order_by(Message.created_at))).scalars().all()
    lc_msgs = []
    for m in msgs:
        if m.role == "user": lc_msgs.append(HumanMessage(content=m.content))
        elif m.role == "assistant": lc_msgs.append(AIMessage(content=m.content))

    customer = None
    row = (await db.execute(select(Customer).where(Customer.phone == call.from_number).limit(1))).scalars().first()
    if row:
        customer = {"nombre": row.name, "telefono": row.phone, "tier": row.tier, "notas": row.notes}
    context = await retrieve_context(db, body.text)
    graph = build_agent(db, body.call_id, call.from_number)
    state = {"call_id": body.call_id, "caller_number": call.from_number, "messages": lc_msgs, "last_user_text": body.text,
             "stage": "descubrimiento", "customer": customer or {}, "context_docs": context, "intent": "", "pending_transfer": False, "should_hangup": False}
    result = await graph.ainvoke(state)
    reply = (result.get("last_agent_text") or "").strip()
    if not reply:
        for m in reversed(result.get("messages") or []):
            if getattr(m, "type", "") == "ai" and isinstance(m.content, str) and m.content.strip():
                reply = m.content.strip(); break
    reply = reply or "No te he entendido bien, puedes repetirmelo?"
    db.add(Message(call_id=body.call_id, role="assistant", content=reply, meta={"stage": result.get("stage"), "intent": result.get("intent")}))
    call.intent = result.get("intent") or call.intent
    call.outcome = result.get("outcome") or call.outcome
    if result.get("pending_transfer"):
        call.status = "transferred"; call.outcome = "escalated"
    if result.get("should_hangup"):
        call.status = "completed"; call.outcome = call.outcome or "resolved"
    await db.commit()
    await emit("call.transcript", body.call_id, {"role": "assistant", "text": reply, "stage": result.get("stage")})
    await emit("call.state", body.call_id, {"stage": result.get("stage"), "intent": result.get("intent"), "outcome": call.outcome})
    if call.status != "active":
        await emit("call.ended", body.call_id, {"status": call.status})
    return {"reply": reply, "stage": result.get("stage"), "intent": result.get("intent"), "outcome": call.outcome, "transfer": result.get("pending_transfer", False)}
