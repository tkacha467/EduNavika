import os
import sys
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath("."))

from backend.app.core.db_guard import mask_db_credentials, validate_migration_target
from backend.app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Fail-closed: require explicit DATABASE_URL env var or -x db_url=...; reject conflicting targets
x_args = context.get_x_argument(as_dictionary=True)
x_db_url = x_args.get("db_url")
env_db_url = os.environ.get("DATABASE_URL")
if x_db_url and env_db_url and x_db_url.strip() != env_db_url.strip():
    raise RuntimeError(
        "Migration aborted: conflicting migration targets between -x db_url and DATABASE_URL."
    )
raw_db_url = x_db_url or env_db_url
validated_db_url = validate_migration_target(raw_db_url)
# Escape '%' for Python ConfigParser interpolation so percent-encoded passwords survive unchanged
config.set_main_option("sqlalchemy.url", validated_db_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True if url.startswith("sqlite") else False,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    target_url = validate_migration_target(config.get_main_option("sqlalchemy.url"))
    is_sqlite = target_url.startswith("sqlite")

    connect_args = {"timeout": 30.0} if is_sqlite else {}
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        url=target_url,
        poolclass=pool.NullPool,
        connect_args=connect_args,
    )

    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                render_as_batch=is_sqlite,
            )

            with context.begin_transaction():
                context.run_migrations()
    except Exception as exc:
        raise RuntimeError(f"Alembic online migration failed: {mask_db_credentials(str(exc))}") from None
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
