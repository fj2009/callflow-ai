import os
import sys
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


def base_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    # backend/app/core/config.py -> repo root
    return Path(__file__).resolve().parents[3]


def _env_files():
    b = base_dir()
    return (b / ".env", b / "backend" / ".env", ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_env_files(), extra="ignore")

    app_name: str = "CallFlow AI"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8010
    log_level: str = "INFO"
    public_base_url: str = "http://localhost:8010"
    frontend_origin: str = "http://localhost:5173"

    business_name: str = "Tienda Electronica Nova"
    business_industry: str = "retail_electronica"
    business_description: str = "Tienda de electronica de consumo."
    business_language: str = "es-ES"
    agent_name: str = "Sofia"
    agent_voice_id: str = "EXAVITQu4vr4xnSDxMaL"
    transfer_number: str = "+34900111222"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_tts_model: str = "gpt-4o-mini-tts"
    openai_tts_voice: str = "alloy"
    openai_stt_model: str = "gpt-4o-mini-transcribe"

    deepgram_api_key: str = ""
    deepgram_model: str = "nova-2"
    deepgram_language: str = "es"

    elevenlabs_api_key: str = ""
    elevenlabs_model_id: str = "eleven_multilingual_v2"

    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""
    twilio_validate_signature: bool = False

    redis_url: str = "redis://localhost:6380/0"
    database_url: str = "postgresql+asyncpg://callflow:callflow@localhost:5436/callflow"
    use_sqlite_fallback: bool = True
    sqlite_path: str = ""

    rag_embedding_model: str = "text-embedding-3-small"
    rag_top_k: int = 4

    @property
    def data_dir(self) -> Path:
        d = base_dir() / "data"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def database_url_effective(self) -> str:
        if self.use_sqlite_fallback:
            path = Path(self.sqlite_path) if self.sqlite_path else (self.data_dir / "callflow.db")
            path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite+aiosqlite:///{path.as_posix()}"
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
