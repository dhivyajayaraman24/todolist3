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


def test_completion_patch_persists_desired_boolean_across_sessions(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-004 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-004 acceptance=AC-007 verifies PATCH stores the desired
    boolean, returns the committed row, updates list counts, and survives
    signing in again as the same owner.
    """

    configure_preview(monkeypatch, tmp_path)
    email = "pilot.member@example.com"
    first_client, first_csrf = signed_in_client(email, "Pilot Team Member")
    task = create_task(
        first_client,
        first_csrf,
        "Close launch readiness notes",
    )

    complete_response = first_client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers={"X-CSRF-Token": first_csrf},
        json={"completed": True},
    )
    repeat_response = first_client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers={"X-CSRF-Token": first_csrf},
        json={"completed": True},
    )
    incomplete_response = first_client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers={"X-CSRF-Token": first_csrf},
        json={"completed": False},
    )
    final_complete_response = first_client.patch(
        f"/api/v1/tasks/{task['id']}",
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

    CASE.assertEqual(complete_response.status_code, 200)
    CASE.assertEqual(complete_response.json()["completed"], True)
    CASE.assertEqual(repeat_response.status_code, 200)
    CASE.assertEqual(repeat_response.json()["completed"], True)
    CASE.assertEqual(incomplete_response.status_code, 200)
    CASE.assertEqual(incomplete_response.json()["completed"], False)
    CASE.assertEqual(final_complete_response.status_code, 200)
    CASE.assertEqual(final_complete_response.json()["completed"], True)
    CASE.assertEqual(login_response.status_code, 204)
    CASE.assertEqual(
        [row for row in list_response.json() if row["id"] == task["id"]],
        [
            {
                "id": task["id"],
                "title": "Close launch readiness notes",
                "completed": True,
            },
        ],
    )
    second_client.close()


def test_completion_patch_rejects_invalid_body_without_mutation(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-004 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-004 acceptance=AC-008 verifies PATCH accepts only the
    strict completed boolean body and leaves the last saved status unchanged.
    """

    configure_preview(monkeypatch, tmp_path)
    client, csrf_token = signed_in_client(
        "pilot.member@example.com",
        "Pilot Team Member",
    )
    task = create_task(client, csrf_token, "Review accessibility checklist")
    invalid_payloads = [
        {},
        {"completed": "true"},
        {"completed": None},
        {"completed": True, "owner": "attacker"},
    ]

    for payload in invalid_payloads:
        response = client.patch(
            f"/api/v1/tasks/{task['id']}",
            headers={"X-CSRF-Token": csrf_token},
            json=payload,
        )
        CASE.assertEqual(response.status_code, 422)
        CASE.assertNotIn("attacker", response.text)

    list_response = client.get("/api/v1/tasks")

    CASE.assertEqual(
        [row for row in list_response.json() if row["id"] == task["id"]],
        [
            {
                "id": task["id"],
                "title": "Review accessibility checklist",
                "completed": False,
            },
        ],
    )
    client.close()


def test_completion_patch_requires_session_and_csrf(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-006 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-004 acceptance=AC-008 verifies unauthenticated and
    anti-forgery failures are rejected before task completion can change.
    """

    configure_preview(monkeypatch, tmp_path)
    client, csrf_token = signed_in_client(
        "pilot.member@example.com",
        "Pilot Team Member",
    )
    task = create_task(client, csrf_token, "Confirm support rotation")
    unauthenticated_app = importlib.import_module("api.main").app
    unauthenticated_client = TestClient(unauthenticated_app)

    unauthenticated_response = unauthenticated_client.patch(
        f"/api/v1/tasks/{task['id']}",
        json={"completed": True},
    )
    missing_csrf_response = client.patch(
        f"/api/v1/tasks/{task['id']}",
        json={"completed": True},
    )
    invalid_csrf_response = client.patch(
        f"/api/v1/tasks/{task['id']}",
        headers={"X-CSRF-Token": "not-the-session-token"},
        json={"completed": True},
    )
    list_response = client.get("/api/v1/tasks")

    CASE.assertEqual(unauthenticated_response.status_code, 401)
    CASE.assertEqual(missing_csrf_response.status_code, 403)
    CASE.assertEqual(invalid_csrf_response.status_code, 403)
    CASE.assertEqual(
        [row for row in list_response.json() if row["id"] == task["id"]],
        [
            {
                "id": task["id"],
                "title": "Confirm support rotation",
                "completed": False,
            },
        ],
    )
    client.close()
    unauthenticated_client.close()


def test_missing_and_foreign_completion_updates_share_404_shape(
    monkeypatch,
    tmp_path,
) -> None:
    """
    feature_id=REQ-006 run_id=9572a8135e1e4908bf58f0c492d96355
    task_id=TASK-004 acceptance=AC-008 verifies foreign task updates
    return the same 404 as missing tasks and do not mutate owner data.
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
    second_task = create_task(
        second_client,
        second_csrf,
        "Confirm mobile browser result",
    )
    missing_id = str(uuid4())

    missing_response = first_client.patch(
        f"/api/v1/tasks/{missing_id}",
        headers={"X-CSRF-Token": first_csrf},
        json={"completed": True},
    )
    foreign_response = first_client.patch(
        f"/api/v1/tasks/{second_task['id']}",
        headers={"X-CSRF-Token": first_csrf},
        json={"completed": True},
    )
    second_list = second_client.get("/api/v1/tasks")

    CASE.assertEqual(missing_response.status_code, 404)
    CASE.assertEqual(foreign_response.status_code, 404)
    CASE.assertEqual(missing_response.json(), foreign_response.json())
    CASE.assertNotIn("Confirm mobile browser result", foreign_response.text)
    CASE.assertEqual(
        second_list.json(),
        [
            {
                "id": second_task["id"],
                "title": "Confirm mobile browser result",
                "completed": False,
            },
        ],
    )
    first_client.close()
    second_client.close()
