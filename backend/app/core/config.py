import os
from pathlib import Path, PureWindowsPath
from typing import List
from urllib.parse import urlparse
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, model_validator
from sqlalchemy.engine.url import make_url

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEV_DEFAULT_CORS_ORIGINS: List[str] = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3001",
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
_PROTECTED_DB_FILENAMES = {
    "edunavika.db",
    "edunavika_runtime.db",
    "ce3b_staging_reconstructed.db",
    "ce3b_staging_work.db",
}
_PROTECTED_DB_RESOLVED_PATHS = {
    (_REPO_ROOT / "edunavika.db").resolve(),
    (_REPO_ROOT / "data" / "edunavika_runtime.db").resolve(),
    (_REPO_ROOT / "data" / "recovery" / "validated" / "nl03r" / "ce3b_staging_reconstructed.db").resolve(),
    (_REPO_ROOT / "data" / "recovery" / "validated" / "nl_validate" / "ce3b_staging_work.db").resolve(),
}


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

    # P1 Auth Rate Limiting & Trusted Proxy Configuration
    TRUSTED_PROXIES: List[str] = Field(
        default_factory=list,
        description="Explicit list of trusted reverse-proxy IPs/CIDRs permitted to supply X-Forwarded-For.",
    )
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=300, ge=30, le=3600)
    AUTH_RATE_LIMIT_LOGIN_ACCOUNT: int = Field(default=5, ge=1, le=100)
    AUTH_RATE_LIMIT_LOGIN_IP: int = Field(default=20, ge=1, le=500)
    AUTH_RATE_LIMIT_REGISTER_ACCOUNT: int = Field(default=5, ge=1, le=100)
    AUTH_RATE_LIMIT_REGISTER_IP: int = Field(default=10, ge=1, le=500)
    AUTH_RATE_LIMIT_RESET_ACCOUNT: int = Field(default=5, ge=1, le=100)
    AUTH_RATE_LIMIT_RESET_IP: int = Field(default=15, ge=1, le=500)
    
    # CORS
    # Production never inherits localhost/test defaults; missing config fails closed ([]).
    BACKEND_CORS_ORIGINS: List[str] = Field(default_factory=list)
    
    # On-Device SLM (Small Language Model) Inference
    EDUNAVIKA_LOCAL_MODEL_PATH: str = Field(
        default=os.getenv("EDUNAVIKA_LOCAL_MODEL_PATH", ""),
        description="Filesystem path to local GGUF model weights (e.g. models/qwen2.5-0.5b-instruct-q4_k_m.gguf). Relative paths resolve from repository root. If empty or invalid, system falls back to deterministic explanation engine."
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
    ENABLE_GROUNDED_TUTOR_V2: bool = Field(
        default=os.getenv("ENABLE_GROUNDED_TUTOR_V2", "false").strip().lower() in {"1", "true", "yes"},
        description="Feature flag enabling Stage 1.7.26A.4.2 grounded tutor pipeline on /exams/copilot/ask"
    )
    GROUNDED_TUTOR_RETRIEVAL_MODE: str = Field(
        default=os.getenv("GROUNDED_TUTOR_RETRIEVAL_MODE", "bm25_chunk"),
        description="Retrieval mode for grounded tutor v2 (default: bm25_chunk)"
    )
    ENABLE_NEURO_SYMBOLIC_MATH: bool = Field(
        default=os.getenv("ENABLE_NEURO_SYMBOLIC_MATH", "false").strip().lower() in {"1", "true", "yes"},
        description="Experimental feature flag for Stage 1.7.26A.5 deterministic neuro-symbolic math solver"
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

        env_lower = (self.ENV or "").strip().lower()
        is_prod = env_lower in {"production", "prod"}

        if "BACKEND_CORS_ORIGINS" not in self.model_fields_set:
            if not is_prod and env_lower in {"development", "demo", "testing"}:
                self.BACKEND_CORS_ORIGINS = list(_DEV_DEFAULT_CORS_ORIGINS)
            else:
                self.BACKEND_CORS_ORIGINS = []

        cleaned_origins: List[str] = []
        for origin in self.BACKEND_CORS_ORIGINS:
            o = (origin or "").strip()
            if not o:
                continue
            if o == "*":
                raise ValueError("Wildcard '*' in BACKEND_CORS_ORIGINS is forbidden when credentials are enabled")
            parsed_origin = urlparse(o)
            if parsed_origin.scheme not in {"http", "https"} or not parsed_origin.netloc:
                raise ValueError(f"Invalid CORS origin format: '{o}'")
            if is_prod and (parsed_origin.hostname or "").lower() in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}:
                raise ValueError(f"Production BACKEND_CORS_ORIGINS cannot include loopback origin '{o}'")
            cleaned_origins.append(o)
        self.BACKEND_CORS_ORIGINS = cleaned_origins

        if is_prod:
            if len(self.SECRET_KEY) < 32 or "insecure" in self.SECRET_KEY.lower():
                raise ValueError("Production requires an environment-supplied SECRET_KEY of at least 32 characters")
            if backend_name != "postgresql":
                raise ValueError("Production requires an explicitly configured PostgreSQL DATABASE_URL")

        if self.ALLOW_DEV_DEMO_FIXTURES:
            if env_lower not in {"development", "demo"}:
                raise ValueError("ALLOW_DEV_DEMO_FIXTURES is forbidden outside development/demo environments")
            if backend_name != "sqlite":
                raise ValueError("ALLOW_DEV_DEMO_FIXTURES is only permitted for disposable SQLite databases")
            db_target = (parsed_url.database or "").strip()
            if db_target and db_target != ":memory:":
                raw_path = Path(db_target)
                candidate = raw_path if raw_path.is_absolute() else (_REPO_ROOT / raw_path)
                resolved = candidate.resolve()
                if (
                    raw_path.name.lower() in _PROTECTED_DB_FILENAMES
                    or PureWindowsPath(db_target).name.lower() in _PROTECTED_DB_FILENAMES
                    or resolved.name.lower() in _PROTECTED_DB_FILENAMES
                    or resolved in _PROTECTED_DB_RESOLVED_PATHS
                ):
                    raise ValueError("ALLOW_DEV_DEMO_FIXTURES cannot target protected runtime, historical, or staging databases")
        if self.EDUNAVIKA_LOCAL_MODEL_PATH:
            raw_model_path = self.EDUNAVIKA_LOCAL_MODEL_PATH.strip()
            model_path_obj = Path(raw_model_path)
            if not model_path_obj.is_absolute() and not (len(raw_model_path) >= 2 and raw_model_path[1] == ":"):
                self.EDUNAVIKA_LOCAL_MODEL_PATH = str((_REPO_ROOT / model_path_obj).resolve())
        return self


settings = Settings()
