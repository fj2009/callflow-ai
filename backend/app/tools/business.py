import re
from datetime import datetime
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Product, Customer, Order, ToolCallLog
from app.core.events import emit

# --- implementaciones puras (testeables, reutilizadas por LangChain tools) ---

async def consultar_catalogo(db: AsyncSession, query: str = "", categoria: str = "", sku: str = "", limit: int = 5) -> dict:
    stmt = select(Product).where(Product.active == 1)
    if sku:
        stmt = stmt.where(Product.sku.ilike(f"%{sku}%"))
    if categoria:
        stmt = stmt.where(Product.category.ilike(f"%{categoria}%"))
    if query:
        like = f"%{query}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.description.ilike(like), Product.sku.ilike(like), Product.category.ilike(like)))
    rows = (await db.execute(stmt.limit(limit))).scalars().all()
    return {
        "items": [
            {"sku": p.sku, "nombre": p.name, "categoria": p.category, "precio": p.price, "moneda": p.currency, "stock": p.stock, "descripcion": p.description}
            for p in rows
        ],
        "total": len(rows),
    }


async def consultar_crm(db: AsyncSession, telefono: str = "", nombre: str = "") -> dict:
    stmt = select(Customer)
    if telefono:
        stmt = stmt.where(Customer.phone == telefono)
    elif nombre:
        stmt = stmt.where(Customer.name.ilike(f"%{nombre}%"))
    else:
        return {"encontrado": False, "motivo": "sin_criterio"}
    row = (await db.execute(stmt.limit(1))).scalars().first()
    if not row:
        return {"encontrado": False}
    return {"encontrado": True, "cliente": {"id": row.id, "nombre": row.name, "telefono": row.phone, "email": row.email, "tier": row.tier, "notas": row.notes}}


async def actualizar_crm(db: AsyncSession, call_id: str, telefono: str, nombre: str = "", email: str = "", notas: str = "", interes: str = "", etapa: str = "lead") -> dict:
    row = (await db.execute(select(Customer).where(Customer.phone == telefono).limit(1))).scalars().first()
    if not row:
        row = Customer(phone=telefono, name=nombre, email=email, notes=notas)
        db.add(row)
    else:
        if nombre:
            row.name = nombre
        if email:
            row.email = email
    nota = f"[{datetime.utcnow().isoformat()}] call={call_id} etapa={etapa} interes={interes} {notas}".strip()
    row.notes = (row.notes + "\n" + nota).strip() if row.notes else nota
    await db.commit()
    await db.refresh(row)
    return {"ok": True, "cliente_id": row.id, "telefono": row.phone, "etapa": etapa}


async def transferir_a_humano(call_id: str, motivo: str, numero_destino: str) -> dict:
    await emit("call.transfer_requested", call_id, {"motivo": motivo, "destino": numero_destino})
    return {"ok": True, "accion": "transferir", "motivo": motivo, "destino": numero_destino}


async def enviar_sms(telefono: str, mensaje: str, call_id: str = "") -> dict:
    # Integracion real via Twilio si hay credenciales; fallback a log simulado.
    from app.core.config import get_settings
    settings = get_settings()
    if settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_phone_number:
        try:
            from twilio.rest import Client
            client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
            msg = client.messages.create(body=mensaje, from_=settings.twilio_phone_number, to=telefono)
            return {"ok": True, "sid": msg.sid, "estado": msg.status, "simulado": False}
        except Exception as e:
            return {"ok": False, "error": str(e), "simulado": False}
    # modo local/sin credenciales
    safe = re.sub(r"\s+", " ", mensaje).strip()[:300]
    return {"ok": True, "simulado": True, "telefono": telefono, "mensaje": safe, "nota": "Configura TWILIO_* para envio real."}


async def log_tool_call(db: AsyncSession, call_id: str, name: str, arguments: dict, result: dict, status: str, latency_ms: int) -> None:
    db.add(ToolCallLog(call_id=call_id, name=name, arguments=arguments, result=result, status=status, latency_ms=latency_ms))
    await db.commit()
    await emit("tool.call", call_id, {"name": name, "arguments": arguments, "result": result, "status": status, "latency_ms": latency_ms})
