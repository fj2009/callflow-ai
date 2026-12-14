from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models import Product, Customer

PRODUCTS = [
    dict(sku="MOV-001", name="NovaPhone X", category="moviles", description="Smartphone 6.5\" OLED, 128GB, 5G, camara 50MP.", price=699.0, stock=12),
    dict(sku="MOV-002", name="NovaPhone Lite", category="moviles", description="Smartphone 6.1\" 128GB, bateria 5000mAh.", price=349.0, stock=30),
    dict(sku="LAP-001", name="NovaBook 14", category="portatiles", description="Portatil 14\" i5, 16GB RAM, 512GB SSD.", price=899.0, stock=8),
    dict(sku="AUD-001", name="NovaBuds Pro", category="audio", description="Auriculares TWS con cancelacion de ruido.", price=129.0, stock=40),
    dict(sku="AUD-002", name="NovaHead 360", category="audio", description="Auriculares diadema Bluetooth, 40h bateria.", price=89.0, stock=25),
    dict(sku="ACC-001", name="Cargador USB-C 45W", category="accesorios", description="Cargador rapido USB-C PD 45W.", price=29.0, stock=100),
]

CUSTOMERS = [
    dict(phone="+34600111222", name="Ana Perez", email="ana@example.com", tier="gold", notes="Compro NovaPhone Lite hace 3 meses."),
    dict(phone="+34600333444", name="Luis Garcia", email="luis@example.com", tier="standard", notes="Interesado en portatiles."),
]


async def seed_if_empty(db: AsyncSession) -> None:
    existing = (await db.execute(select(Product.id).limit(1))).first()
    if existing:
        return
    for p in PRODUCTS:
        db.add(Product(**p))
    for c in CUSTOMERS:
        db.add(Customer(**c))
    await db.commit()
