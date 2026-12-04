"""Application configuration loaded from environment variables / .env."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ManuSense API"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+psycopg://manusense:manusense@localhost:5432/manusense"
    # "queue" = normal connection pool (long-running server). "null" = open a connection per request and
    # disable prepared statements: required behind a transaction-mode pooler such as Supabase port 6543
    # when the API runs as serverless functions.
    database_pool: str = "queue"
    # Optional direct/session connection for migrations and seeding (transaction poolers break DDL batches).
    migration_database_url: str = ""

    # No default on purpose: a guessable signing key would let anyone forge tokens.
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    cors_origins: str = "http://localhost:3000"

    # Local LLM (optional). The assistant works without it.
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = ""  # empty = auto-select first installed model
    ollama_timeout_seconds: float = 60.0

    # Data / ML paths
    data_dir: Path = BACKEND_DIR / "data"
    artifacts_dir: Path = BACKEND_DIR / "app" / "ml" / "artifacts"

    max_upload_mb: int = 10
    allow_registration: bool = True
    demo_user_password: str = ""  # empty = public demo password (local use only)

    @field_validator("jwt_secret_key")
    @classmethod
    def _reject_placeholder_secret(cls, v: str) -> str:
        if v.lower().startswith(("replace-with", "change-me", "changeme", "your-secret")):
            raise ValueError("JWT_SECRET_KEY is a placeholder. Run `python -m scripts.init_env` or set a random value of 32+ characters.")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
