"""Seed preview access and starter task records."""

from __future__ import annotations

import sys
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from api.db import (
    app_user,
    bootstrap_schema,
    get_session_factory,
    get_settings,
    task,
)
from api.sessions import PREVIEW_ISSUER, hash_password

DISPLAY_LABEL = "Pilot Team Member"
STARTER_TASKS = [
    (
        "11111111-1111-4111-8111-111111111111",
        "Confirm kickoff notes",
        False,
    ),
    (
        "22222222-2222-4222-8222-222222222222",
        "Send browser support questions",
        False,
    ),
    (
        "33333333-3333-4333-8333-333333333333",
        "Review weekly priority list",
        True,
    ),
]


def seed_demo_access() -> None:
    """Seed the initial preview login and idempotent starter records."""

    settings = get_settings()
    bootstrap_schema()
    session_factory = get_session_factory()
    email = settings.seed_admin_email.strip().lower()
    now = datetime.now(UTC)

    with session_factory() as db_session:
        existing_user = db_session.execute(
            select(app_user).where(
                app_user.c.owner_issuer == PREVIEW_ISSUER,
                app_user.c.owner_subject == email,
            ),
        ).mappings().first()

        if settings.seed_initial_login and existing_user is None:
            db_session.execute(
                app_user.insert().values(
                    owner_issuer=PREVIEW_ISSUER,
                    owner_subject=email,
                    email=email,
                    password_hash=hash_password(settings.seed_admin_password),
                    role=settings.seed_admin_role,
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
                    role=settings.seed_admin_role,
                    display_label=DISPLAY_LABEL,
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
    except SQLAlchemyError as exc:
        error_name = exc.__class__.__name__
        print(f"Database seeding failed: {error_name}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
