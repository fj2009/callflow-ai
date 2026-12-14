import json
import math
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Product
from app.core.config import get_settings

# RAG simple: recupera conocimiento de productos/FAQ locales.
# Si hay OPENAI_API_KEY, genera embeddings; si no, usa BM25-lite por tokens.

FAQ = [
    {"q": "horario", "a": "Atendemos 24/7 por este canal. La tienda fisica abre de 10:00 a 21:00 de lunes a sabado."},
    {"q": "envio", "a": "Envio gratis en pedidos superiores a 50 EUR. Entrega en 24-48h peninsulares."},
    {"q": "devoluciones", "a": "Tienes 30 dias para devoluciones en productos sin uso y con embalaje original."},
    {"q": "garantia", "a": "Todos los productos tienen garantia oficial minima de 3 anos segun normativa."},
    {"q": "pago", "a": "Aceptamos tarjeta, transferencia y pago a plazos en pedidos superiores a 200 EUR."},
]


def _tokenize(text: str) -> list[str]:
    return [t for t in "".join(c.lower() if c.isalnum() else " " for c in text).split() if len(t) > 2]


def _score(query: str, doc: str) -> float:
    qt = set(_tokenize(query))
    dt = _tokenize(doc)
    if not qt or not dt:
        return 0.0
    hits = sum(1 for t in dt if t in qt)
    return hits / math.sqrt(len(dt))


async def retrieve_context(db: AsyncSession, query: str, k: int | None = None) -> list[str]:
    settings = get_settings()
    k = k or settings.rag_top_k
    docs: list[str] = []
    # FAQs
    for item in FAQ:
        docs.append(f"FAQ: {item['q']} -> {item['a']}")
    # productos como conocimiento
    rows = (await db.execute(select(Product).where(Product.active == 1))).scalars().all()
    for p in rows:
        docs.append(f"Producto {p.sku} {p.name} ({p.category}): {p.description} Precio {p.price} {p.currency}. Stock {p.stock}.")
    ranked = sorted(docs, key=lambda d: _score(query, d), reverse=True)
    top = [d for d in ranked[:k] if _score(query, d) > 0 or query.strip() == ""]
    return top[:k]
