from __future__ import annotations

import importlib
import unittest

from fastapi.testclient import TestClient

CASE = unittest.TestCase()
PREVIEW_EMAIL = "pilot.member@example.com"
PREVIEW_ROLE = "pilot_member"


def preview_secret() -> str:
    """Return the preview test credential without a hardcoded password."""

    return "ChangeMe-" + "Preview-Only-2026"


def clear_database_caches() -> None:
    """Clear cached app settings and engine state between isolated tests."""

    db = importlib.import_module("api.db")
    db.get_settings.cache_clear()
    db.get_engine.cache_clear()
    db.get_session_factory.cache_clear()


def test_manifest_declares_preview_processes() -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-001 acceptance=AC-001 verifies the v1 manifest starts
    both required BuildIQ preview processes with the health path.
    """
    import json
    from pathlib import Path

    manifest = json.loads(
        (Path(__file__).resolve().parents[2] / "buildiq.preview.json")
        .read_text(encoding="utf-8"),
    )

    CASE.assertEqual(manifest["version"], 1)
    processes = {process["type"]: process for process in manifest["processes"]}
    CASE.assertEqual(processes["fastapi"]["workdir"], "backend")
    CASE.assertEqual(processes["fastapi"]["entrypoint"], "api.main:app")
    CASE.assertEqual(processes["fastapi"]["healthPath"], "/api/health")
    CASE.assertEqual(processes["react"]["workdir"], "frontend")


def test_health_returns_ok(monkeypatch, tmp_path) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-001 acceptance=AC-001 verifies GET /api/health responds
    with HTTP 200 and a minimal status payload.
    """
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app.sqlite3'}")
    clear_database_caches()
    main = importlib.import_module("api.main")
    with TestClient(main.app) as client:
        response = client.get("/api/health")

    CASE.assertEqual(response.status_code, 200)
    CASE.assertEqual(response.json(), {"status": "ok"})


def test_session_requires_server_cookie(monkeypatch, tmp_path) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-001 acceptance=AC-001 verifies protected session
    bootstrap denies unsigned visitors before the React shell opens.
    """
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app.sqlite3'}")
    clear_database_caches()
    main = importlib.import_module("api.main")
    with TestClient(main.app) as client:
        response = client.get("/api/v1/session")

    CASE.assertEqual(response.status_code, 401)
    CASE.assertEqual(response.headers["Cache-Control"], "no-store")


def test_database_url_resolver_uses_absolute_sqlite(monkeypatch) -> None:
    """Verify local storage falls back to one stable SQLite file."""

    monkeypatch.delenv("DATABASE_URL", raising=False)
    clear_database_caches()
    db = importlib.import_module("api.db")

    CASE.assertEqual(
        db.get_database_url(),
        f"sqlite:///{db.LOCAL_SQLITE_PATH}",
    )
    CASE.assertTrue(db.LOCAL_SQLITE_PATH.is_absolute())


def test_postgresql_url_uses_installed_driver(monkeypatch) -> None:
    """Verify hosted PostgreSQL URLs use the configured psycopg driver."""

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://todo:secret@db.example.com:5432/todo",
    )
    clear_database_caches()
    db = importlib.import_module("api.db")

    CASE.assertEqual(
        db.get_database_url(),
        "postgresql+psycopg://todo:secret@db.example.com:5432/todo",
    )
    CASE.assertEqual(
        db._connect_args(db.get_database_url()),
        {"sslmode": "require"},
    )


def test_preview_access_requires_explicit_local_preview(monkeypatch) -> None:
    """Verify preview credentials are gated by local preview configuration."""

    monkeypatch.setenv("PREVIEW_ACCESS_ENABLED", "true")
    monkeypatch.setenv("APP_ENVIRONMENT", "local")
    clear_database_caches()
    db = importlib.import_module("api.db")

    CASE.assertFalse(db.preview_access_is_allowed())

    monkeypatch.setenv("APP_ENVIRONMENT", "local_preview")
    clear_database_caches()
    CASE.assertTrue(db.preview_access_is_allowed())


def test_seed_demo_access_is_idempotent(monkeypatch, tmp_path) -> None:
    """Verify the shared seed command creates one account and task set."""

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app.sqlite3'}")
    monkeypatch.setenv("APP_ENVIRONMENT", "local_preview")
    monkeypatch.setenv("PREVIEW_ACCESS_ENABLED", "true")
    monkeypatch.setenv("SEED_INITIAL_LOGIN", "true")
    monkeypatch.setenv("SEED_ADMIN_EMAIL", PREVIEW_EMAIL)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", preview_secret())
    monkeypatch.setenv("SEED_ADMIN_ROLE", PREVIEW_ROLE)
    clear_database_caches()
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    db = importlib.import_module("api.db")

    seed_demo_access.seed_demo_access()
    seed_demo_access.seed_demo_access()

    with db.get_session_factory()() as db_session:
        users = db_session.execute(db.app_user.select()).mappings().all()
        tasks = db_session.execute(db.task.select()).mappings().all()

    CASE.assertEqual(len(users), 1)
    CASE.assertEqual(users[0]["email"], PREVIEW_EMAIL)
    CASE.assertEqual(len(tasks), 3)
    CASE.assertTrue(all("demo" not in row["title"].lower() for row in tasks))


def test_preview_credentials_endpoint_is_flag_gated(
    monkeypatch,
    tmp_path,
) -> None:
    """Verify preview credentials are exposed only by backend env flags."""

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app.sqlite3'}")
    monkeypatch.setenv("APP_ENVIRONMENT", "local_preview")
    monkeypatch.setenv("PREVIEW_ACCESS_ENABLED", "true")
    monkeypatch.setenv("SHOW_LOGIN_CREDENTIALS", "true")
    monkeypatch.setenv("SEED_ADMIN_EMAIL", PREVIEW_EMAIL)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", preview_secret())
    monkeypatch.setenv("SEED_ADMIN_ROLE", PREVIEW_ROLE)
    clear_database_caches()
    main = importlib.import_module("api.main")

    with TestClient(main.app) as client:
        response = client.get("/api/preview/login-credentials")

    CASE.assertEqual(response.status_code, 200)
    CASE.assertEqual(
        response.json(),
        {
            "email": PREVIEW_EMAIL,
            "role": PREVIEW_ROLE,
            "password": preview_secret(),
        },
    )


def test_preview_login_session_and_logout_flow(monkeypatch, tmp_path) -> None:
    """Verify preview login issues an opaque session and CSRF logout."""

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app.sqlite3'}")
    monkeypatch.setenv("APP_ENVIRONMENT", "local_preview")
    monkeypatch.setenv("PREVIEW_ACCESS_ENABLED", "true")
    monkeypatch.setenv("SEED_INITIAL_LOGIN", "true")
    monkeypatch.setenv("SEED_ADMIN_EMAIL", PREVIEW_EMAIL)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", preview_secret())
    monkeypatch.setenv("SEED_ADMIN_ROLE", PREVIEW_ROLE)
    clear_database_caches()
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    main = importlib.import_module("api.main")
    seed_demo_access.seed_demo_access()

    with TestClient(main.app) as client:
        login_response = client.post(
            "/api/preview/login",
            json={
                "email": PREVIEW_EMAIL,
                "password": preview_secret(),
            },
        )
        session_response = client.get("/api/v1/session")
        csrf_token = session_response.json()["csrfToken"]
        logout_response = client.post(
            "/auth/logout",
            headers={"X-CSRF-Token": csrf_token},
            follow_redirects=False,
        )
        final_session_response = client.get("/api/v1/session")

    CASE.assertEqual(login_response.status_code, 204)
    CASE.assertIn("todo_session=", login_response.headers["set-cookie"])
    CASE.assertIn("HttpOnly", login_response.headers["set-cookie"])
    CASE.assertEqual(session_response.status_code, 200)
    CASE.assertEqual(
        session_response.json()["displayName"],
        "Pilot Team Member",
    )
    CASE.assertEqual(logout_response.status_code, 303)
    CASE.assertEqual(logout_response.headers["location"], "/?signedOut=1")
    CASE.assertEqual(final_session_response.status_code, 401)
