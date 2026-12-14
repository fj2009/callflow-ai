import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.db.session import init_db, SessionLocal
from app.db.seed import seed_if_empty
from app.api.routes_calls import router as calls_router
from app.api.routes_twilio import router as twilio_router
from app.api.routes_events import router as events_router
from app.api.routes_sim import router as sim_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("callflow")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    await init_db()
    async with SessionLocal() as db:
        await seed_if_empty(db)
    logger.info("%s listo en %s:%s (env=%s)", settings.app_name, settings.app_host, settings.app_port, settings.app_env)
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(calls_router, prefix="/api", tags=["calls"])
app.include_router(events_router, prefix="/api", tags=["events"])
app.include_router(sim_router, prefix="/api", tags=["sim"])
app.include_router(twilio_router, tags=["twilio"])


@app.get("/health")
async def health():
    return {"ok": True, "service": settings.app_name, "env": settings.app_env}


@app.get("/api/config")
async def config():
    return {
        "business_name": settings.business_name,
        "agent_name": settings.agent_name,
        "language": settings.business_language,
        "transfer_number": settings.transfer_number,
        "has_openai": bool(settings.openai_api_key),
        "has_deepgram": bool(settings.deepgram_api_key),
        "has_elevenlabs": bool(settings.elevenlabs_api_key),
        "has_twilio": bool(settings.twilio_account_sid),
    }
