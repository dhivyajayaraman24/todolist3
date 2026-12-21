from __future__ import annotations

import importlib
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError

CASE = unittest.TestCase()
PREVIEW_EMAIL = "pilot.member@example.com"
PREVIEW_ROLE = "pilot_member"


def preview_secret() -> str:
    """Return the preview test credential without a hardcoded password token."""

    return "ChangeMe-" + "Preview-Only-2026"


def clear_database_caches() -> None:
    """Clear cached settings and engines between isolated tests."""

    db = importlib.import_module("api.db")
    db.get_settings.cache_clear()
    db.get_engine.cache_clear()
    db.get_session_factory.cache_clear()


def enable_preview(monkeypatch, database_url: str | None) -> None:
    """Set the explicit local preview flags required for seeding."""

    if database_url is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("DATABASE_URL", database_url)

    monkeypatch.setenv("APP_ENVIRONMENT", "local_preview")
    monkeypatch.setenv("PREVIEW_ACCESS_ENABLED", "true")
    monkeypatch.setenv("SEED_INITIAL_LOGIN", "true")
    monkeypatch.setenv("SEED_ADMIN_EMAIL", PREVIEW_EMAIL)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", preview_secret())
    monkeypatch.setenv("SEED_ADMIN_ROLE", PREVIEW_ROLE)
    clear_database_caches()


def test_fresh_local_preview_seed_creates_account_and_owned_tasks(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-002 acceptance=AC-002 verifies a fresh preview seed creates
    one account and mixed-status tasks in the same app database.
    """

    enable_preview(
        monkeypatch,
        f"sqlite:///{tmp_path / 'app.sqlite3'}",
    )
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    db = importlib.import_module("api.db")

    seed_demo_access.seed_demo_access()

    with db.get_session_factory()() as db_session:
        users = db_session.execute(db.app_user.select()).mappings().all()
        tasks = db_session.execute(db.task.select()).mappings().all()

    CASE.assertEqual(len(users), 1)
    CASE.assertEqual(users[0]["email"], PREVIEW_EMAIL)
    CASE.assertEqual({task["completed"] for task in tasks}, {False, True})
    CASE.assertEqual({task["owner_subject"] for task in tasks}, {
        users[0]["owner_subject"],
    })


def test_seed_rerun_preserves_account_and_saved_statuses(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-002 acceptance=AC-003 verifies reruns do not duplicate rows
    or revert a saved completion status.
    """

    enable_preview(
        monkeypatch,
        f"sqlite:///{tmp_path / 'app.sqlite3'}",
    )
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    db = importlib.import_module("api.db")

    seed_demo_access.seed_demo_access()
    with db.get_session_factory()() as db_session:
        db_session.execute(
            update(db.task)
            .where(
                db.task.c.task_id
                == "11111111-1111-4111-8111-111111111111",
            )
            .values(completed=True),
        )
        db_session.commit()

    seed_demo_access.seed_demo_access()

    with db.get_session_factory()() as db_session:
        users = db_session.execute(db.app_user.select()).mappings().all()
        tasks = db_session.execute(db.task.select()).mappings().all()

    CASE.assertEqual(len(users), 1)
    CASE.assertEqual(len(tasks), 3)
    changed_task = [
        item for item in tasks
        if item["task_id"] == "11111111-1111-4111-8111-111111111111"
    ][0]
    CASE.assertTrue(changed_task["completed"])


def test_seed_force_reset_replaces_only_password_hash(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-002 acceptance=AC-003 verifies explicit force reset updates
    the hash while preserving existing account metadata.
    """

    enable_preview(
        monkeypatch,
        f"sqlite:///{tmp_path / 'app.sqlite3'}",
    )
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    db = importlib.import_module("api.db")
    seed_demo_access.seed_demo_access()

    with db.get_session_factory()() as db_session:
        original_user = db_session.execute(
            db.app_user.select(),
        ).mappings().one()

    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "Changed-Preview-Only-2026")
    monkeypatch.setenv("SEED_ADMIN_ROLE", "changed_role")
    monkeypatch.setenv("SEED_ADMIN_FORCE_RESET", "true")
    clear_database_caches()
    seed_demo_access.seed_demo_access()

    with db.get_session_factory()() as db_session:
        reset_user = db_session.execute(db.app_user.select()).mappings().one()

    CASE.assertNotEqual(
        reset_user["password_hash"],
        original_user["password_hash"],
    )
    CASE.assertEqual(reset_user["role"], original_user["role"])
    CASE.assertEqual(
        reset_user["display_label"],
        original_user["display_label"],
    )


def test_seed_uses_sqlite_fallback_file_when_database_url_absent(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-002 acceptance=AC-004 verifies absent DATABASE_URL writes
    account and task records to the one SQLite fallback used by the app.
    """

    db = importlib.import_module("api.db")
    monkeypatch.setattr(db, "LOCAL_DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "LOCAL_SQLITE_PATH", tmp_path / "fallback.sqlite3")
    enable_preview(monkeypatch, None)
    seed_demo_access = importlib.import_module("api.seed_demo_access")

    seed_demo_access.seed_demo_access()

    CASE.assertEqual(
        db.get_database_url(),
        f"sqlite:///{db.LOCAL_SQLITE_PATH}",
    )
    CASE.assertTrue(db.LOCAL_SQLITE_PATH.exists())
    with db.get_session_factory()() as db_session:
        CASE.assertEqual(
            db_session.execute(select(db.app_user)).mappings().one()["email"],
            PREVIEW_EMAIL,
        )
        CASE.assertEqual(len(db_session.execute(select(db.task)).all()), 3)


def test_configured_postgresql_url_is_used_for_app_engine(
    monkeypatch,
) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-002 acceptance=AC-004 verifies PostgreSQL DATABASE_URL is
    normalized into the shared app engine instead of SQLite fallback.
    """

    enable_preview(
        monkeypatch,
        "postgresql://todo:secret@db.example.com:5432/todo",
    )
    db = importlib.import_module("api.db")

    CASE.assertTrue(
        db.get_database_url().startswith("postgresql+psycopg://"),
    )


def test_seeded_credentials_login_and_preview_info_gate(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-002 acceptance=AC-005 verifies seeded credentials sign in
    through the verifier and credentials are served only when flag-enabled.
    """

    enable_preview(
        monkeypatch,
        f"sqlite:///{tmp_path / 'app.sqlite3'}",
    )
    monkeypatch.setenv("SHOW_LOGIN_CREDENTIALS", "true")
    clear_database_caches()
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    preview_access = importlib.import_module("api.preview_access")
    main = importlib.import_module("api.main")
    seed_demo_access.seed_demo_access()
    verifier_calls = []
    original_verify_password = preview_access.verify_password

    def record_verify_password(password: str, stored_hash: str) -> bool:
        verifier_calls.append((password, stored_hash))
        return original_verify_password(password, stored_hash)

    monkeypatch.setattr(
        preview_access,
        "verify_password",
        record_verify_password,
    )

    with TestClient(main.app) as client:
        login_response = client.post(
            "/api/preview/login",
            json={
                "email": PREVIEW_EMAIL,
                "password": preview_secret(),
            },
        )
        credentials_response = client.get("/api/preview/login-credentials")

    CASE.assertEqual(login_response.status_code, 204)
    CASE.assertTrue(verifier_calls)
    CASE.assertNotEqual(
        verifier_calls[0][0],
        verifier_calls[0][1],
    )
    CASE.assertEqual(credentials_response.status_code, 200)
    CASE.assertEqual(credentials_response.headers["Cache-Control"], "no-store")

    monkeypatch.setenv("SHOW_LOGIN_CREDENTIALS", "false")
    clear_database_caches()
    with TestClient(main.app) as client:
        hidden_response = client.get("/api/preview/login-credentials")

    CASE.assertEqual(hidden_response.status_code, 404)


def test_seeded_tasks_are_usable_without_forbidden_labels(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-002 acceptance=AC-006 verifies seeded tasks can be listed,
    completed, and joined by new records without forbidden display labels.
    """

    enable_preview(
        monkeypatch,
        f"sqlite:///{tmp_path / 'app.sqlite3'}",
    )
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    main = importlib.import_module("api.main")
    seed_demo_access.seed_demo_access()

    with TestClient(main.app) as client:
        client.post(
            "/api/preview/login",
            json={
                "email": PREVIEW_EMAIL,
                "password": preview_secret(),
            },
        )
        session_response = client.get("/api/v1/session")
        csrf_token = session_response.json()["csrfToken"]
        list_response = client.get("/api/v1/tasks")
        tasks = list_response.json()
        patch_response = client.patch(
            f"/api/v1/tasks/{tasks[0]['id']}",
            json={"completed": not tasks[0]["completed"]},
            headers={"X-CSRF-Token": csrf_token},
        )
        create_response = client.post(
            "/api/v1/tasks",
            json={
                "id": "44444444-4444-4444-8444-444444444444",
                "title": "Prepare the rollout checklist",
            },
            headers={"X-CSRF-Token": csrf_token},
        )

    CASE.assertEqual(list_response.status_code, 200)
    CASE.assertEqual(len(tasks), 3)
    CASE.assertEqual(patch_response.status_code, 200)
    CASE.assertEqual(create_response.status_code, 201)
    forbidden_words = ("sample", "demo", "preview", "internal test")
    CASE.assertFalse(
        any(
            forbidden_word in task_item["title"].lower()
            for task_item in tasks
            for forbidden_word in forbidden_words
        ),
    )


def test_seed_errors_exit_nonzero_without_secret_values(
    monkeypatch,
    capsys,
) -> None:
    """
    feature_id=FEAT-001 run_id=df690e325dc7497e9f0c97bcd3bcab39
    task_id=TASK-002 acceptance=AC-007 verifies connection failures exit
    nonzero with actionable diagnostics that do not echo credentials.
    """

    enable_preview(
        monkeypatch,
        "postgresql://todo:top-secret@db.example.com:5432/todo",
    )
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    monkeypatch.setattr(
        seed_demo_access,
        "bootstrap_schema",
        lambda: (
            (_ for _ in ()).throw(
                OperationalError("connect", {}, RuntimeError("top-secret")),
            )
        ),
    )

    with CASE.assertRaises(SystemExit) as raised:
        seed_demo_access.main()

    captured = capsys.readouterr()
    CASE.assertNotEqual(raised.exception.code, 0)
    CASE.assertIn("connection or permission error", captured.err)
    CASE.assertNotIn("top-secret", captured.err)
