"""Seed FEAT-001 accounts and tasks into the configured preview database."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path


E2E_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = E2E_ROOT.parent
BACKEND_ROOT = PROJECT_ROOT / "backend"
SEED_PATH = (
    E2E_ROOT
    / "fixtures"
    / "feat-001-private-to-do-list-with-company-login.seed.json"
)
PASSWORD = "ChangeMe-Feature001-Preview-Only-2026"
ROLE = "pilot_member"

sys.path.insert(0, str(BACKEND_ROOT))

from api import db  # noqa: E402
from api import sessions  # noqa: E402


def account_email(account: dict[str, object]) -> str:
    """Return the preview-login subject used by local e2e tests."""

    return f"{account['verifiedSubject']}@buildiq.local"


def main() -> None:
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    accounts = seed["accounts"]
    now = datetime.now(UTC)

    db.get_settings.cache_clear()
    db.get_engine.cache_clear()
    db.get_session_factory.cache_clear()
    db.bootstrap_schema()

    with db.get_session_factory()() as db_session:
        for account in accounts.values():
            email = account_email(account)
            db_session.execute(
                db.task.delete().where(
                    db.task.c.owner_issuer == sessions.PREVIEW_ISSUER,
                    db.task.c.owner_subject == email,
                ),
            )
            db_session.execute(
                db.app_session.delete().where(
                    db.app_session.c.owner_issuer == sessions.PREVIEW_ISSUER,
                    db.app_session.c.owner_subject == email,
                ),
            )
            db_session.execute(
                db.app_user.delete().where(
                    db.app_user.c.owner_issuer == sessions.PREVIEW_ISSUER,
                    db.app_user.c.owner_subject == email,
                ),
            )

        for account in accounts.values():
            email = account_email(account)
            db_session.execute(
                db.app_user.insert().values(
                    owner_issuer=sessions.PREVIEW_ISSUER,
                    owner_subject=email,
                    email=email,
                    password_hash=sessions.hash_password(PASSWORD),
                    role=ROLE,
                    display_label=account["displayName"],
                    created_at=now,
                ),
            )
            for task_record in account["tasks"]:
                db_session.execute(
                    db.task.insert().values(
                        task_id=task_record["id"],
                        owner_issuer=sessions.PREVIEW_ISSUER,
                        owner_subject=email,
                        title=task_record["title"],
                        completed=task_record["completed"],
                        created_at=now,
                        updated_at=now,
                    ),
                )

        db_session.commit()


if __name__ == "__main__":
    main()
