import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, model_validator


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
    
    # Security
    SECRET_KEY: str = Field(default="")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15  # 15 minutes (short-lived access token; refreshed silently via refresh cookie)
    ALGORITHM: str = "HS256"
    
    # CORS
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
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
    
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore"
    )

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.ENV.lower() in {"production", "prod"}:
            if len(self.SECRET_KEY) < 32 or "insecure" in self.SECRET_KEY.lower():
                raise ValueError("Production requires an environment-supplied SECRET_KEY of at least 32 characters")
            if not self.DATABASE_URL or self.DATABASE_URL.startswith("sqlite:///"):
                raise ValueError("Production requires an explicitly configured non-SQLite DATABASE_URL")
        return self


settings = Settings()
