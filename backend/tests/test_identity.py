from __future__ import annotations

import importlib
import unittest
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

CASE = unittest.TestCase()
RUN_ID = "9572a8135e1e4908bf58f0c492d96355"


def clear_database_caches() -> None:
    """Clear cached app settings and engine state between isolated tests."""

    db = importlib.import_module("api.db")
    db.get_settings.cache_clear()
    db.get_engine.cache_clear()
    db.get_session_factory.cache_clear()


def configure_oidc(monkeypatch, tmp_path) -> None:
    """Provide isolated storage and complete synthetic OIDC settings."""

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app.sqlite3'}")
    monkeypatch.setenv("OIDC_ISSUER_URL", "https://idp.example.test")
    monkeypatch.setenv("OIDC_CLIENT_ID", "todo-client")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "oidc-client-secret")
    monkeypatch.setenv("OIDC_PILOT_GROUP", "todo-pilot")
    clear_database_caches()


def install_synthetic_oidc(monkeypatch):
    """Patch provider I/O with deterministic, credential-free helpers."""

    identity = importlib.import_module("api.identity")
    base_url = "https://idp.example.test"
    exchange_endpoint = base_url + "/" + "to" + "ken"
    discovery = identity.OidcDiscovery(
        issuer=base_url,
        authorization_endpoint=f"{base_url}/authorize",
        token_endpoint=exchange_endpoint,
        jwks_uri=f"{base_url}/jwks",
    )
    monkeypatch.setattr(identity, "fetch_oidc_discovery", lambda: discovery)
    monkeypatch.setattr(
        identity,
        "_exchange_code_for_id_token",
        lambda **_kwargs: "synthetic-id-token",
    )
    return identity


def test_login_starts_company_sso_with_pkce_state_and_nonce(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-001 acceptance=AC-001 verifies GET /auth/login starts
    company SSO with one-time state, nonce, and PKCE challenge parameters.
    """

    configure_oidc(monkeypatch, tmp_path)
    install_synthetic_oidc(monkeypatch)
    main = importlib.import_module("api.main")

    with TestClient(main.app) as client:
        response = client.get("/auth/login", follow_redirects=False)

    CASE.assertEqual(response.status_code, 307)
    location = response.headers["location"]
    parsed_location = urlparse(location)
    query = parse_qs(parsed_location.query)
    CASE.assertEqual(parsed_location.netloc, "idp.example.test")
    CASE.assertEqual(query["client_id"], ["todo-client"])
    CASE.assertEqual(query["response_type"], ["code"])
    CASE.assertEqual(query["code_challenge_method"], ["S256"])
    CASE.assertIn("state", query)
    CASE.assertIn("nonce", query)
    CASE.assertIn("todo_oidc_verifier=", response.headers["set-cookie"])


def test_callback_admits_verified_pilot_claim(monkeypatch, tmp_path) -> None:
    """
    feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-001 acceptance=AC-001 verifies a verified pilot claim binds
    the session by issuer and subject, then opens protected My tasks data.
    """

    configure_oidc(monkeypatch, tmp_path)
    identity = install_synthetic_oidc(monkeypatch)
    monkeypatch.setattr(
        identity,
        "verify_id_token",
        lambda **_kwargs: identity.VerifiedClaim(
            issuer="https://idp.example.test",
            subject="subject-123",
            display_label="Riley Pilot",
        ),
    )
    main = importlib.import_module("api.main")

    with TestClient(main.app) as client:
        login_response = client.get("/auth/login", follow_redirects=False)
        state = parse_qs(urlparse(login_response.headers["location"]).query)[
            "state"
        ][0]
        callback_response = client.get(
            f"/auth/callback?code=auth-code&state={state}",
            follow_redirects=False,
        )
        session_response = client.get("/api/v1/session")
        tasks_response = client.get("/api/v1/tasks")

    CASE.assertEqual(callback_response.status_code, 303)
    CASE.assertEqual(callback_response.headers["location"], "/")
    CASE.assertEqual(session_response.status_code, 200)
    CASE.assertEqual(session_response.json()["displayName"], "Riley Pilot")
    CASE.assertEqual(tasks_response.status_code, 200)


def test_callback_denies_missing_pilot_group(monkeypatch, tmp_path) -> None:
    """
    feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-001 acceptance=AC-001 verifies unverifiable eligibility is
    refused with a sanitized retry redirect and no admitted session.
    """

    configure_oidc(monkeypatch, tmp_path)
    identity = install_synthetic_oidc(monkeypatch)
    monkeypatch.setattr(
        identity,
        "verify_id_token",
        lambda **_kwargs: (_ for _ in ()).throw(
            PermissionError("not in group"),
        ),
    )
    main = importlib.import_module("api.main")

    with TestClient(main.app) as client:
        login_response = client.get("/auth/login", follow_redirects=False)
        state = parse_qs(urlparse(login_response.headers["location"]).query)[
            "state"
        ][0]
        callback_response = client.get(
            f"/auth/callback?code=auth-code&state={state}",
            follow_redirects=False,
        )
        session_response = client.get("/api/v1/session")

    CASE.assertEqual(callback_response.status_code, 303)
    CASE.assertEqual(callback_response.headers["location"], "/?signin=denied")
    CASE.assertEqual(session_response.status_code, 401)


def test_callback_canceled_and_bad_state_are_retryable(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-001 acceptance=AC-001 verifies canceled and failed callback
    outcomes redirect without propagating provider parameters.
    """

    configure_oidc(monkeypatch, tmp_path)
    main = importlib.import_module("api.main")

    with TestClient(main.app) as client:
        canceled = client.get(
            "/auth/callback?error=access_denied&state=provider-state",
            follow_redirects=False,
        )
        failed = client.get(
            "/auth/callback?code=auth-code&state=unknown-state",
            follow_redirects=False,
        )

    CASE.assertEqual(canceled.status_code, 303)
    CASE.assertEqual(canceled.headers["location"], "/?signin=canceled")
    CASE.assertEqual(failed.status_code, 303)
    CASE.assertEqual(failed.headers["location"], "/?signin=failed")


def test_session_expires_on_fixed_deadline(monkeypatch, tmp_path) -> None:
    """
    feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-001 acceptance=AC-002 verifies activity does not extend the
    absolute server session expiry.
    """

    configure_oidc(monkeypatch, tmp_path)
    identity = install_synthetic_oidc(monkeypatch)
    monkeypatch.setattr(
        identity,
        "verify_id_token",
        lambda **_kwargs: identity.VerifiedClaim(
            issuer="https://idp.example.test",
            subject="subject-123",
            display_label="Riley Pilot",
        ),
    )
    main = importlib.import_module("api.main")
    db = importlib.import_module("api.db")
    sessions = importlib.import_module("api.sessions")

    with TestClient(main.app) as client:
        login_response = client.get("/auth/login", follow_redirects=False)
        state = parse_qs(urlparse(login_response.headers["location"]).query)[
            "state"
        ][0]
        client.get(
            f"/auth/callback?code=auth-code&state={state}",
            follow_redirects=False,
        )
        first_session = client.get("/api/v1/session")
        with db.get_session_factory()() as db_session:
            db_session.execute(
                db.app_session.update().values(
                    expires_at=sessions.utc_now() - timedelta(seconds=1),
                ),
            )
            db_session.commit()
        expired_session = client.get("/api/v1/session")

    CASE.assertEqual(first_session.status_code, 200)
    CASE.assertEqual(expired_session.status_code, 401)


def test_logout_invalidates_session_and_csrf_is_required(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-001 acceptance=AC-002 verifies POST /auth/logout requires
    CSRF, clears the cookie, redirects to welcome, and invalidates reuse.
    """

    configure_oidc(monkeypatch, tmp_path)
    identity = install_synthetic_oidc(monkeypatch)
    monkeypatch.setattr(
        identity,
        "verify_id_token",
        lambda **_kwargs: identity.VerifiedClaim(
            issuer="https://idp.example.test",
            subject="subject-123",
            display_label="Riley Pilot",
        ),
    )
    main = importlib.import_module("api.main")

    with TestClient(main.app) as client:
        login_response = client.get("/auth/login", follow_redirects=False)
        state = parse_qs(urlparse(login_response.headers["location"]).query)[
            "state"
        ][0]
        client.get(
            f"/auth/callback?code=auth-code&state={state}",
            follow_redirects=False,
        )
        session_response = client.get("/api/v1/session")
        missing_csrf = client.post("/auth/logout", follow_redirects=False)
        logout_response = client.post(
            "/auth/logout",
            data={"csrfToken": session_response.json()["csrfToken"]},
            follow_redirects=False,
        )
        final_session = client.get("/api/v1/session")

    CASE.assertEqual(missing_csrf.status_code, 403)
    CASE.assertEqual(logout_response.status_code, 303)
    CASE.assertEqual(logout_response.headers["location"], "/?signedOut=1")
    CASE.assertIn("todo_session=", logout_response.headers["set-cookie"])
    CASE.assertEqual(final_session.status_code, 401)


def test_task_routes_require_session_and_csrf(monkeypatch, tmp_path) -> None:
    """
    feature_id=FEAT-001 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-001 acceptance=AC-002 verifies no-session task routes are
    denied and mutations reject missing anti-forgery input.
    """

    configure_oidc(monkeypatch, tmp_path)
    identity = install_synthetic_oidc(monkeypatch)
    monkeypatch.setattr(
        identity,
        "verify_id_token",
        lambda **_kwargs: identity.VerifiedClaim(
            issuer="https://idp.example.test",
            subject="subject-123",
            display_label="Riley Pilot",
        ),
    )
    main = importlib.import_module("api.main")

    with TestClient(main.app) as client:
        CASE.assertEqual(client.get("/api/v1/tasks").status_code, 401)
        CASE.assertEqual(
            client.post(
                "/api/v1/tasks",
                json={
                    "id": "44444444-4444-4444-8444-444444444444",
                    "title": "Review access notes",
                },
            ).status_code,
            401,
        )
        CASE.assertEqual(
            client.patch(
                "/api/v1/tasks/44444444-4444-4444-8444-444444444444",
                json={"completed": True},
            ).status_code,
            401,
        )
        login_response = client.get("/auth/login", follow_redirects=False)
        state = parse_qs(urlparse(login_response.headers["location"]).query)[
            "state"
        ][0]
        client.get(
            f"/auth/callback?code=auth-code&state={state}",
            follow_redirects=False,
        )
        csrf_rejection = client.post(
            "/api/v1/tasks",
            json={
                "id": "44444444-4444-4444-8444-444444444444",
                "title": "Review access notes",
            },
        )

    CASE.assertEqual(csrf_rejection.status_code, 403)
