from typing import Any, Dict, Generator
from sqlalchemy import create_engine, event
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from backend.app.core.config import Settings, settings
from backend.app.core.db_guard import validate_writable_database_target


def build_engine_kwargs(database_url: str, app_settings: Settings = settings) -> Dict[str, Any]:
    """Build dialect-aware SQLAlchemy engine kwargs and fail closed on invalid URLs."""
    validate_writable_database_target(database_url)
    try:
        parsed_url = make_url(database_url)
    except Exception:
        raise ValueError("Invalid DATABASE_URL format.") from None

    backend_name = parsed_url.get_backend_name()
    kwargs: Dict[str, Any] = {"echo": False, "future": True}
    if backend_name == "sqlite":
        kwargs["connect_args"] = {
            "check_same_thread": False,
            "timeout": 30.0,
        }
    elif backend_name == "postgresql":
        kwargs["pool_size"] = app_settings.DB_POOL_SIZE
        kwargs["max_overflow"] = app_settings.DB_MAX_OVERFLOW
        kwargs["pool_timeout"] = app_settings.DB_POOL_TIMEOUT
        kwargs["pool_recycle"] = app_settings.DB_POOL_RECYCLE
        kwargs["pool_pre_ping"] = app_settings.DB_POOL_PRE_PING
    else:
        raise ValueError(f"Unsupported database dialect: '{backend_name}'")
    return kwargs


engine = create_engine(
    settings.DATABASE_URL,
    **build_engine_kwargs(settings.DATABASE_URL, settings),
)

# Enforce foreign key constraints and WAL mode for SQLite
if settings.DATABASE_URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
        except Exception:
            pass
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a database session per request
    and guarantees proper session closing upon request completion.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
