"""Application configuration loaded from environment and optional .env file."""
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AI Music Video Studio"
    database_url: str = "sqlite:///./media/studio.db"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    log_level: str = "INFO"
    runpod_pod_url: str | None = None
    runpod_pod_api_token: str | None = None
    runpod_api_key: str | None = None
    runpod_api_base_url: str = "https://api.runpod.ai/v2"
    runpod_wan22_endpoint_id: str | None = None
    request_timeout_seconds: float = Field(default=120.0, gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
