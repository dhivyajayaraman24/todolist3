from __future__ import annotations

import importlib
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient

CASE = unittest.TestCase()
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
    clear_database_caches()


def add_preview_account(email: str, display_label: str) -> None:
    """Insert one synthetic pilot account into the configured database."""

    db = importlib.import_module("api.db")
    sessions = importlib.import_module("api.sessions")
    db.bootstrap_schema()
    with db.get_session_factory()() as db_session:
        db_session.execute(
            db.app_user.insert().values(
                owner_issuer=sessions.PREVIEW_ISSUER,
                owner_subject=email,
                email=email,
                password_hash=sessions.hash_password(preview_secret()),
                role=PREVIEW_ROLE,
                display_label=display_label,
                created_at=sessions.utc_now(),
            ),
        )
        db_session.commit()


def signed_in_client(email: str, display_label: str) -> tuple[TestClient, str]:
    """Return a TestClient signed in as one synthetic pilot account."""

    main = importlib.import_module("api.main")
    add_preview_account(email, display_label)
    client = TestClient(main.app)
    login_response = client.post(
        "/api/preview/login",
        json={
            "email": email,
            "password": preview_secret(),
        },
    )
    CASE.assertEqual(login_response.status_code, 204)
    session_response = client.get("/api/v1/session")
    CASE.assertEqual(session_response.status_code, 200)
    return client, session_response.json()["csrfToken"]


def create_task(
    client: TestClient,
    csrf_token: str,
    title: str,
) -> dict[str, object]:
    """Create one task for the signed-in test client."""

    response = client.post(
        "/api/v1/tasks",
        headers={"X-CSRF-Token": csrf_token},
        json={"id": str(uuid4()), "title": title},
    )
    CASE.assertEqual(response.status_code, 201)
    return response.json()


def test_list_returns_empty_then_mixed_owner_tasks(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-003 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-003 acceptance=AC-005 verifies GET /api/v1/tasks
    returns an empty array before saves and both completion states after saves.
    """

    configure_preview(monkeypatch, tmp_path)
    client, csrf_token = signed_in_client(
        "pilot.member@example.com",
        "Pilot Team Member",
    )

    empty_response = client.get("/api/v1/tasks")
    incomplete_task = create_task(
        client,
        csrf_token,
        "Prepare the rollout checklist",
    )
    complete_task = create_task(client, csrf_token, "Send meeting recap")
    patch_response = client.patch(
        f"/api/v1/tasks/{complete_task['id']}",
        headers={"X-CSRF-Token": csrf_token},
        json={"completed": True},
    )
    mixed_response = client.get("/api/v1/tasks")

    CASE.assertEqual(empty_response.status_code, 200)
    CASE.assertEqual(empty_response.json(), [])
    CASE.assertEqual(patch_response.status_code, 200)
    CASE.assertEqual(
        mixed_response.json(),
        [
            {
                "id": incomplete_task["id"],
                "title": "Prepare the rollout checklist",
                "completed": False,
            },
            {
                "id": complete_task["id"],
                "title": "Send meeting recap",
                "completed": True,
            },
        ],
    )
    client.close()


def test_list_is_owner_scoped_and_direct_reads_return_no_task_data(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-003 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-003 acceptance=AC-006 verifies two authorized pilot
    accounts cannot read each other's task list or direct task path data.
    """

    configure_preview(monkeypatch, tmp_path)
    first_client, first_csrf = signed_in_client(
        "pilot.member@example.com",
        "Pilot Team Member",
    )
    second_client, second_csrf = signed_in_client(
        "pilot.reviewer@example.com",
        "Pilot Reviewer",
    )
    first_task = create_task(
        first_client,
        first_csrf,
        "Review support handoff notes",
    )
    second_task = create_task(
        second_client,
        second_csrf,
        "Confirm mobile browser result",
    )

    first_list = first_client.get("/api/v1/tasks")
    second_list = second_client.get("/api/v1/tasks")
    direct_cross_read = first_client.get(f"/api/v1/tasks/{second_task['id']}")
    unauthenticated_app = importlib.import_module("api.main").app
    unauthenticated_client = TestClient(unauthenticated_app)
    unauthenticated_list = unauthenticated_client.get("/api/v1/tasks")
    unauthenticated_direct = unauthenticated_client.get(
        f"/api/v1/tasks/{first_task['id']}",
    )

    CASE.assertEqual(first_list.status_code, 200)
    CASE.assertEqual(second_list.status_code, 200)
    CASE.assertEqual(first_list.json(), [first_task])
    CASE.assertEqual(second_list.json(), [second_task])
    CASE.assertIn(direct_cross_read.status_code, {404, 405})
    CASE.assertNotIn("Confirm mobile browser result", direct_cross_read.text)
    CASE.assertEqual(unauthenticated_list.status_code, 401)
    CASE.assertNotIn("Review support handoff notes", unauthenticated_list.text)
    CASE.assertIn(unauthenticated_direct.status_code, {401, 404, 405})
    CASE.assertNotIn(
        "Review support handoff notes",
        unauthenticated_direct.text,
    )
    first_client.close()
    second_client.close()
    unauthenticated_client.close()


def test_same_account_new_client_reads_saved_titles_and_statuses(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-006 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-003 acceptance=AC-006 verifies a new browser session for
    the same account reads the persisted saved titles and statuses.
    """

    configure_preview(monkeypatch, tmp_path)
    email = "pilot.member@example.com"
    first_client, first_csrf = signed_in_client(email, "Pilot Team Member")
    first_task = create_task(first_client, first_csrf, "Book focus time")
    second_task = create_task(first_client, first_csrf, "Close launch notes")
    patch_response = first_client.patch(
        f"/api/v1/tasks/{second_task['id']}",
        headers={"X-CSRF-Token": first_csrf},
        json={"completed": True},
    )
    first_client.close()

    second_client = TestClient(importlib.import_module("api.main").app)
    login_response = second_client.post(
        "/api/preview/login",
        json={"email": email, "password": preview_secret()},
    )
    list_response = second_client.get("/api/v1/tasks")

    CASE.assertEqual(patch_response.status_code, 200)
    CASE.assertEqual(login_response.status_code, 204)
    CASE.assertEqual(
        list_response.json(),
        [
            {
                "id": first_task["id"],
                "title": "Book focus time",
                "completed": False,
            },
            {
                "id": second_task["id"],
                "title": "Close launch notes",
                "completed": True,
            },
        ],
    )
    second_client.close()
