from enum import Enum
import secrets
from pathlib import Path
from typing import Any

from pydantic import PostgresDsn, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[3]
_ENV_FILES = [
    _REPO_ROOT / ".env",
    Path(__file__).resolve().parents[2] / ".env",  # backend/.env fallback
]
_RESOLVED_ENV_FILE = next((str(p) for p in _ENV_FILES if p.is_file()), "../.env")


class ModeEnum(str, Enum):
    development = "development"
    production = "production"
    testing = "testing"


class LLMProvider(str, Enum):
    llamacpp = "llamacpp"
    anthropic = "anthropic"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=True,
        env_file=_RESOLVED_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── App ───────────────────────────────────────────────────
    MODE: ModeEnum = ModeEnum.development
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Lenny Growth Assistant"

    # ── JWT / Auth ────────────────────────────────────────────
    SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ALLOW_REGISTRATION: bool = True
    COOKIE_DOMAIN: str | None = None

    # ── Database ──────────────────────────────────────────────
    DATABASE_USER: str = "postgres"
    DATABASE_PASSWORD: str = "postgres"
    DATABASE_HOST: str = "localhost"
    DATABASE_PORT: int = 5433
    DATABASE_NAME: str = "lenny_assistant"

    ASYNC_DATABASE_URI: PostgresDsn | str = ""

    @field_validator("SECRET_KEY", mode="before")
    @classmethod
    def ensure_secret_key(cls, v: str | None) -> str:
        if not v:
            return secrets.token_urlsafe(32)
        return v

    @field_validator("ASYNC_DATABASE_URI", mode="before")
    @classmethod
    def assemble_db_connection(cls, v: str | None, info) -> Any:
        if isinstance(v, str) and v == "":
            data = info.data
            # Skip SSL for local dev (MODE defaults to development)
            mode = data.get("MODE", ModeEnum.development)
            query = "ssl=require" if mode != ModeEnum.development else None
            return PostgresDsn.build(
                scheme="postgresql+asyncpg",
                username=data.get("DATABASE_USER"),
                password=data.get("DATABASE_PASSWORD"),
                host=data.get("DATABASE_HOST"),
                port=data.get("DATABASE_PORT"),
                path=data.get("DATABASE_NAME"),
                query=query,
            )
        return v

    # ── Models (local paths relative to backend/ cwd) ─────────
    MODELS_DIR: str = "../models"
    CHAT_MODEL_FILENAME: str = "Qwen3.5-9B-Q4_K_M.gguf"

    # ── Embeddings ────────────────────────────────────────────
    EMBEDDING_MODEL_ID: str = "jinaai/jina-embeddings-v5-text-nano"
    EMBEDDING_MODEL_SUBDIR: str = "embeddings/jina-embeddings-v5-text-nano"
    EMBEDDING_DEVICE: str = "auto"
    EMBEDDING_DIMENSION: int = 768
    PREWARM_EMBEDDINGS: bool = True

    # ── LLM ───────────────────────────────────────────────────
    LLM_PROVIDER: LLMProvider = LLMProvider.llamacpp
    LLM_BASE_URL: str = "http://localhost:8080/v1"
    LLM_MODEL: str = "qwen3.5-9b"
    LLM_API_KEY: str = "not-needed"
    LLM_CONTEXT_SIZE: int = 8192
    LLM_MAX_TOKENS: int = 1800
    SHIP30_MAX_TOKENS: int = 2400
    ARTIFACT_MAX_TOKENS: int = 2200
    CHAT_MAX_HISTORY_MESSAGES: int = 6
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-sonnet-4-6"

    # ── Transcript corpus ─────────────────────────────────────
    TRANSCRIPT_REPO_URL: str = "https://github.com/ChatPRD/lennys-podcast-transcripts.git"
    TRANSCRIPT_REPO_DIR: str = "../data/lennys-podcast-transcripts"
    AUTO_INGEST: bool = True
    AUTO_RESTORE_SEED: bool = True

    # Pre-built RAG seed (pg_dump tarball — fast restore vs CPU embed)
    SEED_BUNDLE_DIR: str = "../data/seed"
    SEED_BUNDLE_FILENAME: str = "lenny-rag-seed-v1.tar.gz"
    SEED_BUNDLE_URL: str = ""
    SEED_BUNDLE_HF_REPO: str = ""

    # ── RAG ───────────────────────────────────────────────────
    RAG_CHUNK_SIZE: int = 1800
    RAG_CHUNK_OVERLAP: int = 250
    RAG_MIN_SCORE: float = 0.35
    RAG_RETRIEVAL_LIMIT: int = 12
    INGEST_EMBED_BATCH_SIZE: int = 64
    INGEST_TORCH_THREADS: int = 0
    INGEST_EPISODE_SLEEP_MS: int = 0

    @computed_field  # type: ignore[prop-decorator]
    @property
    def models_dir_resolved(self) -> Path:
        return Path(self.MODELS_DIR).resolve()

    @computed_field  # type: ignore[prop-decorator]
    @property
    def chat_model_path_resolved(self) -> Path:
        return self.models_dir_resolved / self.CHAT_MODEL_FILENAME

    @computed_field  # type: ignore[prop-decorator]
    @property
    def embedding_model_path_resolved(self) -> Path:
        return self.models_dir_resolved / self.EMBEDDING_MODEL_SUBDIR

    @computed_field  # type: ignore[prop-decorator]
    @property
    def transcript_repo_dir_resolved(self) -> Path:
        return Path(self.TRANSCRIPT_REPO_DIR).resolve()

    @computed_field  # type: ignore[prop-decorator]
    @property
    def seed_bundle_dir_resolved(self) -> Path:
        return Path(self.SEED_BUNDLE_DIR).resolve()

    @property
    def sync_database_uri(self) -> str:
        return (
            f"postgresql://{self.DATABASE_USER}:{self.DATABASE_PASSWORD}"
            f"@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"
        )


settings = Settings()
