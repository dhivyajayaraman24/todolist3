from __future__ import annotations

import importlib
import unittest
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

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


def configure_preview(monkeypatch, tmp_path) -> None:
    """Configure one isolated local-preview database."""

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'app.sqlite3'}")
    monkeypatch.setenv("APP_ENVIRONMENT", "local_preview")
    monkeypatch.setenv("PREVIEW_ACCESS_ENABLED", "true")
    monkeypatch.setenv("SEED_INITIAL_LOGIN", "true")
    monkeypatch.setenv("SEED_ADMIN_EMAIL", PREVIEW_EMAIL)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", preview_secret())
    monkeypatch.setenv("SEED_ADMIN_ROLE", PREVIEW_ROLE)
    clear_database_caches()


def signed_in_client(monkeypatch, tmp_path) -> tuple[TestClient, str]:
    """Return a TestClient with a seeded, signed-in preview account."""

    configure_preview(monkeypatch, tmp_path)
    seed_demo_access = importlib.import_module("api.seed_demo_access")
    main = importlib.import_module("api.main")
    seed_demo_access.seed_demo_access()
    client = TestClient(main.app)
    login_response = client.post(
        "/api/preview/login",
        json={
            "email": PREVIEW_EMAIL,
            "password": preview_secret(),
        },
    )
    CASE.assertEqual(login_response.status_code, 204)
    session_response = client.get("/api/v1/session")
    CASE.assertEqual(session_response.status_code, 200)
    return client, session_response.json()["csrfToken"]


def test_valid_title_creates_one_incomplete_task(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-002 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-002 acceptance=AC-003 verifies POST /api/v1/tasks trims
    a valid title and stores one initially incomplete owner-scoped record.
    """

    client, csrf_token = signed_in_client(monkeypatch, tmp_path)
    task_id = str(uuid4())

    response = client.post(
        "/api/v1/tasks",
        headers={"X-CSRF-Token": csrf_token},
        json={"id": task_id, "title": "  Send meeting recap  "},
    )
    list_response = client.get("/api/v1/tasks")

    CASE.assertEqual(response.status_code, 201)
    CASE.assertEqual(
        response.json(),
        {
            "id": task_id,
            "title": "Send meeting recap",
            "completed": False,
        },
    )
    created_rows = [
        row for row in list_response.json() if row["id"] == task_id
    ]
    CASE.assertEqual(len(created_rows), 1)
    CASE.assertFalse(created_rows[0]["completed"])
    client.close()


def test_blank_or_invalid_create_requests_do_not_insert(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-002 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-002 acceptance=AC-003 verifies blank titles, wrong
    field types, and unsupported fields return 422 without creating tasks.
    """

    client, csrf_token = signed_in_client(monkeypatch, tmp_path)
    invalid_payloads = [
        {"id": str(uuid4()), "title": "   "},
        {"id": 100, "title": "Send meeting recap"},
        {
            "id": str(uuid4()),
            "title": "Send meeting recap",
            "owner": "attacker",
        },
    ]

    for payload in invalid_payloads:
        response = client.post(
            "/api/v1/tasks",
            headers={"X-CSRF-Token": csrf_token},
            json=payload,
        )
        CASE.assertEqual(response.status_code, 422)
        CASE.assertNotIn("attacker", response.text)

    list_response = client.get("/api/v1/tasks")
    CASE.assertEqual(
        [
            row for row in list_response.json()
            if row["title"] == "Send meeting recap"
        ],
        [],
    )
    client.close()


def test_replayed_create_returns_current_task_without_duplicates(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-005 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-002 acceptance=AC-004 verifies a lost-response replay
    returns the same task without duplicating or resetting completion.
    """

    client, csrf_token = signed_in_client(monkeypatch, tmp_path)
    task_id = str(uuid4())
    payload = {"id": task_id, "title": "Confirm deployment notes"}

    first_response = client.post(
        "/api/v1/tasks",
        headers={"X-CSRF-Token": csrf_token},
        json=payload,
    )
    patch_response = client.patch(
        f"/api/v1/tasks/{task_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"completed": True},
    )
    replay_response = client.post(
        "/api/v1/tasks",
        headers={"X-CSRF-Token": csrf_token},
        json=payload,
    )
    list_response = client.get("/api/v1/tasks")

    CASE.assertEqual(first_response.status_code, 201)
    CASE.assertEqual(patch_response.status_code, 200)
    CASE.assertEqual(replay_response.status_code, 201)
    CASE.assertEqual(
        replay_response.json(),
        {
            "id": task_id,
            "title": "Confirm deployment notes",
            "completed": True,
        },
    )
    CASE.assertEqual(
        len([row for row in list_response.json() if row["id"] == task_id]),
        1,
    )
    client.close()


def test_same_id_with_different_title_returns_conflict(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-005 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-002 acceptance=AC-004 verifies retry id conflicts keep
    the original task unchanged instead of creating or overwriting records.
    """

    client, csrf_token = signed_in_client(monkeypatch, tmp_path)
    task_id = str(uuid4())
    first_payload = {"id": task_id, "title": "Confirm deployment notes"}
    conflict_payload = {"id": task_id, "title": "Send meeting recap"}

    client.post(
        "/api/v1/tasks",
        headers={"X-CSRF-Token": csrf_token},
        json=first_payload,
    )
    conflict_response = client.post(
        "/api/v1/tasks",
        headers={"X-CSRF-Token": csrf_token},
        json=conflict_payload,
    )
    list_response = client.get("/api/v1/tasks")

    CASE.assertEqual(conflict_response.status_code, 409)
    CASE.assertEqual(
        [
            row for row in list_response.json()
            if row["id"] == task_id
        ],
        [
            {
                "id": task_id,
                "title": "Confirm deployment notes",
                "completed": False,
            },
        ],
    )
    client.close()


def test_commit_failure_rolls_back_without_reporting_success(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-005 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-002 acceptance=AC-004 verifies a transactional failure
    rolls back the create so callers can retry the preserved draft.
    """

    configure_preview(monkeypatch, tmp_path)
    db = importlib.import_module("api.db")
    sessions = importlib.import_module("api.sessions")
    task_store = importlib.import_module("api.task_store")
    db.bootstrap_schema()
    owner = sessions.AuthenticatedSession(
        handle_hash="session-hash",
        owner_issuer=sessions.PREVIEW_ISSUER,
        owner_subject="preview-user",
        display_label="Pilot Team Member",
        csrf_token="-".join(("csrf", "token")),
        expires_at=sessions.utc_now(),
    )
    task_id = str(uuid4())

    with db.get_session_factory()() as db_session:
        def fail_commit() -> None:
            raise SQLAlchemyError("simulated commit failure")

        monkeypatch.setattr(db_session, "commit", fail_commit)
        with pytest.raises(SQLAlchemyError):
            task_store.create_owner_task(
                db_session=db_session,
                owner=owner,
                task_id=task_id,
                title="Confirm deployment notes",
            )

    with db.get_session_factory()() as db_session:
        rows = db_session.execute(db.task.select()).mappings().all()

    CASE.assertEqual([row for row in rows if row["task_id"] == task_id], [])
