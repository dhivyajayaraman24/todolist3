"""Seed preview access and starter task records."""

from __future__ import annotations

import sys
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from api.db import (
    app_user,
    bootstrap_schema,
    get_session_factory,
    get_settings,
    preview_access_is_allowed,
    task,
)
from api.sessions import PREVIEW_ISSUER, hash_password

DISPLAY_LABEL = "Pilot Team Member"
CONFIGURATION_ERROR = (
    "Preview seeding requires APP_ENVIRONMENT=local_preview, "
    "PREVIEW_ACCESS_ENABLED=true, SEED_INITIAL_LOGIN=true, and nonblank "
    "SEED_ADMIN_EMAIL, SEED_ADMIN_PASSWORD, and SEED_ADMIN_ROLE values."
)
STARTER_TASKS = [
    (
        "11111111-1111-4111-8111-111111111111",
        "Send the project handoff summary",
        False,
    ),
    (
        "22222222-2222-4222-8222-222222222222",
        "Review the agenda for the team sync",
        False,
    ),
    (
        "33333333-3333-4333-8333-333333333333",
        "Share the workshop notes with Priya",
        True,
    ),
]


class SeedConfigurationError(RuntimeError):
    """Raised when preview seeding is requested outside local preview."""


def seed_demo_access() -> None:
    """Seed the initial preview login and idempotent starter records."""

    settings = get_settings()
    if not settings.seed_initial_login or not preview_access_is_allowed(
        settings,
    ):
        raise SeedConfigurationError(CONFIGURATION_ERROR)

    email = settings.seed_admin_email.strip().lower()
    role = settings.seed_admin_role.strip()
    password = settings.seed_admin_password
    if email == "" or password.strip() == "" or role == "":
        raise SeedConfigurationError(CONFIGURATION_ERROR)

    bootstrap_schema()
    session_factory = get_session_factory()
    now = datetime.now(UTC)

    with session_factory() as db_session:
        existing_user = db_session.execute(
            select(app_user).where(
                app_user.c.owner_issuer == PREVIEW_ISSUER,
                app_user.c.owner_subject == email,
            ),
        ).mappings().first()

        if existing_user is None:
            db_session.execute(
                app_user.insert().values(
                    owner_issuer=PREVIEW_ISSUER,
                    owner_subject=email,
                    email=email,
                    password_hash=hash_password(settings.seed_admin_password),
                    role=role,
                    display_label=DISPLAY_LABEL,
                    created_at=now,
                ),
            )
        elif settings.seed_admin_force_reset and existing_user is not None:
            db_session.execute(
                update(app_user)
                .where(
                    app_user.c.owner_issuer == PREVIEW_ISSUER,
                    app_user.c.owner_subject == email,
                )
                .values(
                    password_hash=hash_password(settings.seed_admin_password),
                ),
            )

        for task_id, title, completed in STARTER_TASKS:
            existing_task = db_session.execute(
                select(task.c.task_id).where(
                    task.c.owner_issuer == PREVIEW_ISSUER,
                    task.c.owner_subject == email,
                    task.c.task_id == task_id,
                ),
            ).first()
            if existing_task is None:
                db_session.execute(
                    task.insert().values(
                        task_id=task_id,
                        owner_issuer=PREVIEW_ISSUER,
                        owner_subject=email,
                        title=title,
                        completed=completed,
                        created_at=now,
                        updated_at=now,
                    ),
                )

        db_session.commit()


def main() -> None:
    """Command-line entrypoint for BuildIQ preview seeding."""

    try:
        seed_demo_access()
    except SeedConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
    except OperationalError as exc:
        print(
            "Database seeding failed: connection or permission error.",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
    except SQLAlchemyError as exc:
        print(
            "Database seeding failed: migration or write error.",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
