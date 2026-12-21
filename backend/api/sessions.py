"""Server-side opaque sessions and CSRF verification helpers."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from api.db import app_session, get_db_session, get_settings

SESSION_LIFETIME = timedelta(hours=8)
PREVIEW_ISSUER = "urn:buildiq:preview-access"


@dataclass(frozen=True)
class AuthenticatedSession:
    """Trusted account context resolved from a server-side session."""

    handle_hash: str
    owner_issuer: str
    owner_subject: str
    display_label: str | None
    csrf_token: str
    expires_at: datetime


def utc_now() -> datetime:
    """Return an aware UTC timestamp."""

    return datetime.now(UTC)


def hash_secret(value: str) -> str:
    """Hash opaque random handles before they enter storage."""

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2 for preview-only login accounts."""

    iterations = 240_000
    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    return f"pbkdf2_sha256${iterations}${salt}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a submitted password against the stored PBKDF2 hash."""

    try:
        algorithm, iterations_text, salt, expected_hash = (
            stored_hash.split("$")
        )
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
    except ValueError:
        return False

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    return hmac.compare_digest(derived.hex(), expected_hash)


def is_secure_cookie_request(request: Request) -> bool:
    """Only local HTTP preview may receive a non-Secure session cookie."""

    return request.url.scheme == "https"


def create_server_session(
    *,
    db_session: Session,
    response: Response,
    request: Request,
    owner_issuer: str,
    owner_subject: str,
    display_label: str | None,
) -> str:
    """Persist a fixed-lifetime session and set its opaque cookie."""

    settings = get_settings()
    handle = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    now = utc_now()
    expires_at = now + SESSION_LIFETIME

    db_session.execute(
        app_session.insert().values(
            handle_hash=hash_secret(handle),
            owner_issuer=owner_issuer,
            owner_subject=owner_subject,
            authorization_result="authorized",
            expires_at=expires_at,
            csrf_token=csrf_token,
            display_label=display_label,
            invalidated_at=None,
            created_at=now,
        ),
    )
    response.set_cookie(
        settings.session_cookie_name,
        handle,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        expires=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=is_secure_cookie_request(request),
        samesite="lax",
        path="/",
    )
    return csrf_token


def clear_session_cookie(response: Response) -> None:
    """Clear the browser session cookie."""

    settings = get_settings()
    response.delete_cookie(settings.session_cookie_name, path="/")


def invalidate_session(db_session: Session, handle_hash: str) -> None:
    """Invalidate a session without deleting its audit-safe record."""

    db_session.execute(
        update(app_session)
        .where(app_session.c.handle_hash == handle_hash)
        .values(invalidated_at=utc_now()),
    )


def _session_from_request(
    *,
    db_session: Session,
    request: Request,
) -> AuthenticatedSession:
    settings = get_settings()
    handle = request.cookies.get(settings.session_cookie_name)
    if not handle:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    row = db_session.execute(
        select(app_session).where(
            app_session.c.handle_hash == hash_secret(handle),
            app_session.c.authorization_result == "authorized",
            app_session.c.invalidated_at.is_(None),
            app_session.c.expires_at > utc_now(),
        ),
    ).mappings().first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    return AuthenticatedSession(
        handle_hash=row["handle_hash"],
        owner_issuer=row["owner_issuer"],
        owner_subject=row["owner_subject"],
        display_label=row["display_label"],
        csrf_token=row["csrf_token"],
        expires_at=row["expires_at"],
    )


def require_session(
    request: Request,
    db_session: Session = Depends(get_db_session),
) -> AuthenticatedSession:
    """Resolve a trusted session or raise 401."""

    return _session_from_request(db_session=db_session, request=request)


def verify_csrf_token(
    active_session: AuthenticatedSession,
    csrf_token: str | None,
) -> None:
    """Verify the session-bound CSRF token for state-changing requests."""

    if not csrf_token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    if not hmac.compare_digest(csrf_token, active_session.csrf_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)


def require_csrf_session(
    request: Request,
    x_csrf_token: str | None = Header(default=None),
    db_session: Session = Depends(get_db_session),
) -> AuthenticatedSession:
    """Resolve a session and verify its submitted CSRF token."""

    active_session = _session_from_request(
        db_session=db_session,
        request=request,
    )
    verify_csrf_token(active_session, x_csrf_token)
    return active_session
