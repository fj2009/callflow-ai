import logging
from contextlib import asynccontextmanager
import sys
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.core.config import get_settings, base_dir
from app.db.session import init_db, SessionLocal
from app.db.seed import seed_if_empty
from app.api.routes_calls import router as calls_router
from app.api.routes_twilio import router as twilio_router
from app.api.routes_events import router as events_router
from app.api.routes_sim import router as sim_router
from app.api.routes_setup import router as setup_router
from app.api.routes_webcall import router as webcall_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("callflow")

def _static_dir() -> Path:
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS) / 'static'
    return base_dir() / 'frontend' / 'dist'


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
app.include_router(setup_router, prefix="/api", tags=["setup"])
app.include_router(webcall_router, tags=["webcall"])
app.include_router(twilio_router, tags=["twilio"])


@app.get("/health")
async def health():
    return {"ok": True, "service": settings.app_name, "env": settings.app_env}


@app.get("/api/config")
async def config():
    s = get_settings()
    return {
        "business_name": s.business_name,
        "agent_name": s.agent_name,
        "language": s.business_language,
        "transfer_number": s.transfer_number,
        "agent_number": s.twilio_phone_number,
        "public_base_url": s.public_base_url,
        "has_openai": bool(s.openai_api_key),
        "has_deepgram": bool(s.deepgram_api_key),
        "has_elevenlabs": bool(s.elevenlabs_api_key),
        "has_twilio": bool(s.twilio_account_sid and s.twilio_auth_token),
        "ready": bool(s.twilio_account_sid and s.twilio_auth_token and s.twilio_phone_number and s.openai_api_key),
    }

# Frontend estatico (build embebido en ejecutable o frontend/dist en dev)
STATIC_DIR = _static_dir()
if STATIC_DIR.exists():
    assets = STATIC_DIR / 'assets'
    if assets.exists():
        app.mount('/assets', StaticFiles(directory=str(assets)), name='assets')

    @app.get('/{full_path:path}', include_in_schema=False)
    async def spa(full_path: str):
        if full_path.startswith('api') or full_path.startswith('twilio') or full_path.startswith('ws') or full_path.startswith('health'):
            from fastapi import HTTPException
            raise HTTPException(404)
        target = STATIC_DIR / full_path
        if full_path and target.exists() and target.is_file():
            return FileResponse(str(target))
        index = STATIC_DIR / 'index.html'
        if index.exists():
            return FileResponse(str(index))
        from fastapi import HTTPException
        raise HTTPException(404)

