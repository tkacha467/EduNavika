import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, model_validator
from sqlalchemy.engine.url import make_url


class Settings(BaseSettings):
    PROJECT_NAME: str = "EduNavika API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Environment & Database
    ENV: str = Field(default="development")
    DATABASE_URL: str = Field(
        default="sqlite:///./data/edunavika_runtime.db",
        description="Database connection URL. SQLite runtime DB is designated for local development; PostgreSQL is the production and research database."
    )
    DB_POOL_SIZE: int = Field(default=10, ge=1, le=100, description="PostgreSQL connection pool size")
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=200, description="PostgreSQL max overflow connections")
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=300, description="PostgreSQL pool checkout timeout (seconds)")
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60, le=86400, description="PostgreSQL connection recycle age (seconds)")
    DB_POOL_PRE_PING: bool = Field(default=True, description="Enable SQLAlchemy pool_pre_ping liveness checks")
    
    # Security
    SECRET_KEY: str = Field(default="")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15  # 15 minutes (short-lived access token; refreshed silently via refresh cookie)
    ALGORITHM: str = "HS256"
    
    # CORS
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3013",
        "http://127.0.0.1:3013",
        "http://localhost:3014",
        "http://127.0.0.1:3014",
        "http://localhost:3015",
        "http://127.0.0.1:3015",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8001",
        "http://127.0.0.1:8001",
    ]
    
    # On-Device SLM (Small Language Model) Inference
    EDUNAVIKA_LOCAL_MODEL_PATH: str = Field(
        default=os.getenv("EDUNAVIKA_LOCAL_MODEL_PATH", ""),
        description="Filesystem path to local GGUF model weights (e.g. D:/EduNavika/models/qwen2.5-0.5b-instruct-q4_k_m.gguf). If empty or invalid, system falls back to deterministic explanation engine."
    )
    LOCAL_LLM_N_THREADS: int = Field(
        default=4,
        description="Conservative CPU thread count for local GGUF inference on low-resource hardware"
    )
    LOCAL_LLM_N_CTX: int = Field(
        default=2048,
        description="Maximum context window for local on-device SLM inference"
    )
    EDUNAVIKA_LLM_PROVIDER: str = Field(
        default=os.getenv("EDUNAVIKA_LLM_PROVIDER", "auto"),
        description="Local LLM provider selection: auto, ollama, gguf, or deterministic"
    )
    EDUNAVIKA_OLLAMA_URL: str = Field(
        default=os.getenv("EDUNAVIKA_OLLAMA_URL", "http://127.0.0.1:11434"),
        description="Local Ollama server base URL (loopback only)"
    )
    EDUNAVIKA_OLLAMA_MODEL: str = Field(
        default=os.getenv("EDUNAVIKA_OLLAMA_MODEL", "gemma3:4b"),
        description="Configured Ollama model tag (e.g. gemma3:4b)"
    )
    EDUNAVIKA_OLLAMA_TIMEOUT_SECONDS: float = Field(
        default=float(os.getenv("EDUNAVIKA_OLLAMA_TIMEOUT_SECONDS", "90")),
        description="HTTP timeout for local Ollama inference requests"
    )
    EDUNAVIKA_OLLAMA_NUM_CTX: int = Field(
        default=int(os.getenv("EDUNAVIKA_OLLAMA_NUM_CTX", "1024")),
        description="Context window size for Ollama inference"
    )
    EDUNAVIKA_OLLAMA_NUM_PREDICT: int = Field(
        default=int(os.getenv("EDUNAVIKA_OLLAMA_NUM_PREDICT", "256")),
        description="Maximum generated tokens for Ollama inference"
    )
    EDUNAVIKA_MIN_AVAILABLE_RAM_GB: float = Field(
        default=float(os.getenv("EDUNAVIKA_MIN_AVAILABLE_RAM_GB", "6.0")),
        description="Conservative minimum available physical RAM (GB) required before loading/invoking Gemma 3 4B"
    )
    ENABLE_RESEARCH_ADAPTIVE_API: bool = Field(
        default=False,
        description="Feature flag for gated research-only adaptive revision endpoints (disabled by default; never enabled for student production)."
    )
    ALLOW_DEV_DEMO_FIXTURES: bool = Field(
        default=False,
        description="Strictly isolated demo flag allowing tagged development-only fixtures in non-runtime demo DBs only."
    )
    
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore"
    )

    @model_validator(mode="after")
    def validate_production_security(self):
        raw_url = (self.DATABASE_URL or "").strip()
        if not raw_url:
            raise ValueError("DATABASE_URL must be non-empty")
        try:
            parsed_url = make_url(raw_url)
        except Exception:
            raise ValueError("DATABASE_URL is invalid or unparseable") from None
        backend_name = parsed_url.get_backend_name()
        if backend_name not in {"sqlite", "postgresql"}:
            raise ValueError(f"Unsupported DATABASE_URL dialect: '{backend_name}'")

        if self.ENV.lower() in {"production", "prod"}:
            if len(self.SECRET_KEY) < 32 or "insecure" in self.SECRET_KEY.lower():
                raise ValueError("Production requires an environment-supplied SECRET_KEY of at least 32 characters")
            if backend_name != "postgresql":
                raise ValueError("Production requires an explicitly configured PostgreSQL DATABASE_URL")

        if self.ALLOW_DEV_DEMO_FIXTURES:
            if self.ENV.lower() not in {"development", "demo"}:
                raise ValueError("ALLOW_DEV_DEMO_FIXTURES is forbidden outside development/demo environments")
            if "edunavika_runtime.db" in raw_url.lower() or raw_url.lower().endswith("/edunavika.db"):
                raise ValueError("ALLOW_DEV_DEMO_FIXTURES cannot target protected runtime or historical databases")
        return self


settings = Settings()
