"""Company OIDC authorization-code sign-in routes."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import update
from sqlalchemy.orm import Session

from api.db import get_db_session, get_settings, oidc_auth_state
from api.sessions import create_server_session, hash_secret, utc_now

router = APIRouter(tags=["identity"])
LOGGER = logging.getLogger("api.identity")
STATE_LIFETIME = timedelta(minutes=10)
SAFE_RETRY_PATH = "/?signin=failed"


@dataclass(frozen=True)
class OidcDiscovery:
    """Trusted provider endpoints discovered from the configured issuer."""

    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    jwks_uri: str


@dataclass(frozen=True)
class VerifiedClaim:
    """Verified OIDC identity admitted to the pilot workspace."""

    issuer: str
    subject: str
    display_label: str | None


def _request_id(request: Request) -> str:
    request_id = request.headers.get("X-Request-ID")
    if request_id:
        return request_id[:96]
    return secrets.token_urlsafe(12)


def _log_auth_event(
    *,
    request: Request,
    outcome: str,
    reason: str,
) -> None:
    LOGGER.info(
        "identity_outcome",
        extra={
            "request_id": _request_id(request),
            "outcome": outcome,
            "reason": reason,
        },
    )


def _safe_redirect(outcome: str, status_code: int = status.HTTP_303_SEE_OTHER):
    response = RedirectResponse(
        url=f"/?signin={outcome}",
        status_code=status_code,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def _urlsafe_digest(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _code_challenge(code_verifier: str) -> str:
    return _urlsafe_digest(hashlib.sha256(code_verifier.encode()).digest())


def _callback_url(request: Request) -> str:
    return str(request.url_for("auth_callback"))


def _configured_discovery_url() -> str | None:
    issuer_url = get_settings().oidc_issuer_url
    if not issuer_url:
        return None
    return f"{issuer_url.rstrip('/')}/.well-known/openid-configuration"


def fetch_oidc_discovery() -> OidcDiscovery:
    """Fetch provider metadata with a bounded backend-only request."""

    settings = get_settings()
    discovery_url = _configured_discovery_url()
    if discovery_url is None:
        raise RuntimeError("OIDC provider is not configured.")

    with httpx.Client(timeout=settings.oidc_request_timeout_seconds) as client:
        response = client.get(discovery_url)
        response.raise_for_status()
        payload = response.json()

    return OidcDiscovery(
        issuer=str(payload["issuer"]),
        authorization_endpoint=str(payload["authorization_endpoint"]),
        token_endpoint=str(payload["token_endpoint"]),
        jwks_uri=str(payload["jwks_uri"]),
    )


def _exchange_code_for_id_token(
    *,
    code: str,
    code_verifier: str,
    redirect_uri: str,
    discovery: OidcDiscovery,
) -> str:
    settings = get_settings()
    if not settings.oidc_client_id or not settings.oidc_client_secret:
        raise RuntimeError("OIDC client is not configured.")

    payload = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "client_id": settings.oidc_client_id,
        "client_secret": settings.oidc_client_secret,
        "code_verifier": code_verifier,
    }
    headers = {"Accept": "application/json"}

    with httpx.Client(timeout=settings.oidc_request_timeout_seconds) as client:
        response = client.post(
            discovery.token_endpoint,
            data=payload,
            headers=headers,
        )
        response.raise_for_status()
        token_payload = response.json()

    id_token = token_payload.get("id_token")
    if not isinstance(id_token, str) or not id_token:
        raise RuntimeError("OIDC response did not include an ID token.")
    return id_token


def _load_signing_key(id_token: str, discovery: OidcDiscovery) -> Any:
    settings = get_settings()
    header = jwt.get_unverified_header(id_token)
    key_id = header.get("kid")
    algorithm = header.get("alg")
    if not key_id or algorithm != "RS256":
        raise RuntimeError("OIDC token header was not trusted.")

    with httpx.Client(timeout=settings.oidc_request_timeout_seconds) as client:
        response = client.get(discovery.jwks_uri)
        response.raise_for_status()
        key_set = jwt.PyJWKSet.from_dict(response.json())

    for key in key_set.keys:
        if key.key_id == key_id:
            return key.key
    raise RuntimeError("OIDC signing key was not found.")


def verify_id_token(
    *,
    id_token: str,
    expected_nonce_hash: str,
    discovery: OidcDiscovery,
) -> VerifiedClaim:
    """Validate signature, issuer, audience, expiry, nonce, and group."""

    settings = get_settings()
    if not settings.oidc_client_id or not settings.oidc_pilot_group:
        raise RuntimeError("OIDC audience or pilot group is not configured.")

    signing_key = _load_signing_key(id_token, discovery)
    claims = jwt.decode(
        id_token,
        key=signing_key,
        algorithms=["RS256"],
        audience=settings.oidc_client_id,
        issuer=discovery.issuer,
        options={"require": ["exp", "iat", "iss", "sub", "aud", "nonce"]},
    )

    nonce = claims.get("nonce")
    if not isinstance(nonce, str):
        raise RuntimeError("OIDC nonce was missing.")
    if not hmac.compare_digest(hash_secret(nonce), expected_nonce_hash):
        raise RuntimeError("OIDC nonce did not match the session state.")

    groups = claims.get(settings.oidc_group_claim)
    if isinstance(groups, str):
        groups = [groups]
    if (
        not isinstance(groups, list)
        or settings.oidc_pilot_group not in groups
    ):
        raise PermissionError(
            "The verified account is not in the pilot group.",
        )

    subject = claims.get("sub")
    issuer = claims.get("iss")
    if not isinstance(subject, str) or not isinstance(issuer, str):
        raise RuntimeError("OIDC subject or issuer was missing.")

    display_claim = claims.get(settings.oidc_display_claim)
    display_label = display_claim if isinstance(display_claim, str) else None
    return VerifiedClaim(
        issuer=issuer,
        subject=subject,
        display_label=display_label,
    )


@router.get("/auth/login")
def auth_login(
    request: Request,
    db_session: Session = Depends(get_db_session),
):
    """Start company OIDC with PKCE and one-time state/nonce."""

    settings = get_settings()
    try:
        discovery = fetch_oidc_discovery()
    except (httpx.HTTPError, KeyError, RuntimeError, ValueError):
        _log_auth_event(
            request=request,
            outcome="failed",
            reason="provider_discovery_failed",
        )
        return _safe_redirect("failed")

    if not settings.oidc_client_id:
        _log_auth_event(
            request=request,
            outcome="failed",
            reason="missing_client_id",
        )
        return _safe_redirect("failed")

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    code_verifier = secrets.token_urlsafe(64)
    redirect_uri = _callback_url(request)
    now = utc_now()

    db_session.execute(
        oidc_auth_state.insert().values(
            state_hash=hash_secret(state),
            nonce_hash=hash_secret(nonce),
            code_verifier_hash=hash_secret(code_verifier),
            redirect_uri=redirect_uri,
            expires_at=now + STATE_LIFETIME,
            consumed_at=None,
            created_at=now,
        ),
    )

    query = urlencode(
        {
            "response_type": "code",
            "client_id": settings.oidc_client_id,
            "redirect_uri": redirect_uri,
            "scope": settings.oidc_scope,
            "state": state,
            "nonce": nonce,
            "code_challenge": _code_challenge(code_verifier),
            "code_challenge_method": "S256",
        },
    )
    response = RedirectResponse(
        url=f"{discovery.authorization_endpoint}?{query}",
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        "todo_oidc_verifier",
        code_verifier,
        max_age=int(STATE_LIFETIME.total_seconds()),
        expires=int(STATE_LIFETIME.total_seconds()),
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/auth/callback",
    )
    return response


@router.get("/auth/callback", name="auth_callback")
def auth_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db_session: Session = Depends(get_db_session),
):
    """Complete company OIDC and redirect without provider parameters."""

    if error is not None:
        _log_auth_event(
            request=request,
            outcome="canceled",
            reason="provider_returned_error",
        )
        return _safe_redirect("canceled")

    if not code or not state:
        _log_auth_event(
            request=request,
            outcome="failed",
            reason="missing_callback_parameters",
        )
        return _safe_redirect("failed")

    code_verifier = request.cookies.get("todo_oidc_verifier")
    if not code_verifier:
        _log_auth_event(
            request=request,
            outcome="failed",
            reason="missing_pkce_verifier",
        )
        return _safe_redirect("failed")

    now = utc_now()
    state_row = db_session.execute(
        update(oidc_auth_state)
        .where(
            oidc_auth_state.c.state_hash == hash_secret(state),
            oidc_auth_state.c.consumed_at.is_(None),
            oidc_auth_state.c.expires_at > now,
        )
        .values(consumed_at=now)
        .returning(oidc_auth_state),
    ).mappings().first()
    if state_row is None or not hmac.compare_digest(
        state_row["code_verifier_hash"],
        hash_secret(code_verifier),
    ):
        _log_auth_event(
            request=request,
            outcome="failed",
            reason="invalid_state",
        )
        return _safe_redirect("failed")

    try:
        discovery = fetch_oidc_discovery()
        id_token = _exchange_code_for_id_token(
            code=code,
            code_verifier=code_verifier,
            redirect_uri=state_row["redirect_uri"],
            discovery=discovery,
        )
        verified_claim = verify_id_token(
            id_token=id_token,
            expected_nonce_hash=state_row["nonce_hash"],
            discovery=discovery,
        )
    except PermissionError:
        _log_auth_event(
            request=request,
            outcome="denied",
            reason="pilot_group_missing",
        )
        return _safe_redirect("denied")
    except (
        httpx.HTTPError,
        jwt.PyJWTError,
        RuntimeError,
        ValueError,
        KeyError,
    ):
        _log_auth_event(
            request=request,
            outcome="failed",
            reason="callback_verification_failed",
        )
        return _safe_redirect("failed")

    redirect_response = RedirectResponse(
        url="/",
        status_code=status.HTTP_303_SEE_OTHER,
    )
    redirect_response.headers["Cache-Control"] = "no-store"
    redirect_response.delete_cookie(
        "todo_oidc_verifier",
        path="/auth/callback",
    )
    create_server_session(
        db_session=db_session,
        response=redirect_response,
        request=request,
        owner_issuer=verified_claim.issuer,
        owner_subject=verified_claim.subject,
        display_label=verified_claim.display_label,
    )
    _log_auth_event(
        request=request,
        outcome="authorized",
        reason="pilot_group_verified",
    )
    return redirect_response
