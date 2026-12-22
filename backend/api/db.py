"""Shared database configuration and schema bootstrap."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
LOCAL_DATA_DIR = BACKEND_ROOT / ".local"
LOCAL_SQLITE_PATH = LOCAL_DATA_DIR / "todolisttransition.sqlite3"
LOCAL_PREVIEW_ENVIRONMENTS = {"buildiq_preview", "local_preview"}

metadata = MetaData(
    naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": (
            "fk_%(table_name)s_%(column_0_name)s_"
            "%(referred_table_name)s"
        ),
        "pk": "pk_%(table_name)s",
    },
)

app_user = Table(
    "app_user",
    metadata,
    Column("owner_issuer", String(255), primary_key=True),
    Column("owner_subject", String(255), primary_key=True),
    Column("email", String(320), nullable=False, unique=True),
    Column("password_hash", Text, nullable=False),
    Column("role", String(80), nullable=False),
    Column("display_label", String(255), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

app_session = Table(
    "app_session",
    metadata,
    Column("handle_hash", String(64), primary_key=True),
    Column("owner_issuer", String(255), nullable=False),
    Column("owner_subject", String(255), nullable=False),
    Column("authorization_result", String(40), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("csrf_token", String(128), nullable=False),
    Column("display_label", String(255), nullable=True),
    Column("invalidated_at", DateTime(timezone=True), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

oidc_auth_state = Table(
    "oidc_auth_state",
    metadata,
    Column("state_hash", String(64), primary_key=True),
    Column("nonce_hash", String(64), nullable=False),
    Column("code_verifier_hash", String(64), nullable=False),
    Column("redirect_uri", String(512), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("consumed_at", DateTime(timezone=True), nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

task = Table(
    "task",
    metadata,
    Column("task_id", String(36), primary_key=True),
    Column("owner_issuer", String(255), primary_key=True),
    Column("owner_subject", String(255), primary_key=True),
    Column("title", String(255), nullable=False),
    Column("completed", Boolean, nullable=False, default=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)


class Settings(BaseSettings):
    """Runtime settings shared by the app, seed, and tests."""

    database_url: str | None = None
    app_environment: str = "local"
    preview_access_enabled: bool = False
    show_login_credentials: bool = False
    session_cookie_name: str = "todo_session"
    oidc_issuer_url: str | None = None
    oidc_client_id: str | None = None
    oidc_client_secret: str | None = None
    oidc_pilot_group: str | None = None
    oidc_group_claim: str = "groups"
    oidc_display_claim: str = "name"
    oidc_scope: str = "openid profile"
    oidc_request_timeout_seconds: float = 5.0
    seed_admin_email: str = ""
    seed_admin_password: str = ""
    seed_admin_role: str = ""
    seed_initial_login: bool = False
    seed_admin_force_reset: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings loaded from the backend environment."""

    return Settings()


def get_database_url(settings: Settings | None = None) -> str:
    """Return PostgreSQL URL or a stable absolute SQLite fallback URL."""

    active_settings = settings or get_settings()
    if active_settings.database_url:
        return _normalize_database_url(active_settings.database_url)

    LOCAL_DATA_DIR.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{LOCAL_SQLITE_PATH}"


def _normalize_database_url(database_url: str) -> str:
    """Use the installed PostgreSQL driver for hosted database URLs."""

    if database_url.startswith("sqlite:///"):
        sqlite_path = database_url.removeprefix("sqlite:///")
        if sqlite_path and sqlite_path != ":memory:":
            Path(sqlite_path).expanduser().parent.mkdir(
                parents=True,
                exist_ok=True,
            )
        return database_url

    if database_url.startswith("postgresql://"):
        return database_url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1,
        )

    if database_url.startswith("postgres://"):
        return database_url.replace("postgres://", "postgresql+psycopg://", 1)

    return database_url


def _connect_args(database_url: str) -> dict[str, str | bool]:
    if database_url.startswith("sqlite"):
        return {"check_same_thread": False}

    if (
        database_url.startswith("postgresql")
        and "sslmode=" not in database_url
    ):
        return {"sslmode": "require"}

    return {}


def preview_access_is_allowed(settings: Settings | None = None) -> bool:
    """Return whether credential-bearing preview routes may be mounted."""

    active_settings = settings or get_settings()
    return (
        active_settings.preview_access_enabled
        and active_settings.app_environment.lower()
        in LOCAL_PREVIEW_ENVIRONMENTS
    )


@lru_cache
def get_engine() -> Engine:
    """Return the shared SQLAlchemy engine for app and seed commands."""

    database_url = get_database_url()
    return create_engine(
        database_url,
        connect_args=_connect_args(database_url),
        pool_pre_ping=True,
        future=True,
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Return the shared SQLAlchemy session factory."""

    return sessionmaker(bind=get_engine(), expire_on_commit=False, future=True)


def bootstrap_schema() -> None:
    """Create the empty task, user, and session tables when missing."""

    metadata.create_all(get_engine())


def get_db_session() -> Iterator[Session]:
    """FastAPI dependency yielding one database session."""

    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def validate_runtime_configuration() -> None:
    """Reject hosted configurations that still enable preview access."""

    settings = get_settings()
    hosted_environments = {"hosted", "pilot", "production"}
    if settings.app_environment.lower() not in hosted_environments:
        return

    if settings.preview_access_enabled:
        raise RuntimeError("Preview access cannot be enabled when hosted.")

    if not settings.database_url:
        raise RuntimeError("Hosted access requires DATABASE_URL.")

    if not get_database_url(settings).startswith("postgresql+psycopg"):
        raise RuntimeError("Hosted access requires PostgreSQL storage.")

    required_oidc = (
        settings.oidc_issuer_url,
        settings.oidc_client_id,
        settings.oidc_client_secret,
        settings.oidc_pilot_group,
    )
    if any(value is None or value == "" for value in required_oidc):
        raise RuntimeError("Hosted access requires complete OIDC settings.")
