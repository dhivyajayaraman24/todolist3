"""Owner-scoped task persistence helpers."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from api.db import task
from api.sessions import AuthenticatedSession, utc_now


@dataclass(frozen=True)
class TaskRecord:
    """Public task record after owner checks have been applied."""

    id: str
    title: str
    completed: bool


def task_record_from_row(row) -> TaskRecord:
    """Convert a database task row into the public task shape."""

    return TaskRecord(
        id=row["task_id"],
        title=row["title"],
        completed=row["completed"],
    )


def list_owner_tasks(
    *,
    db_session: Session,
    owner: AuthenticatedSession,
) -> list[TaskRecord]:
    """List tasks for the authenticated owner only."""

    rows = db_session.execute(
        select(task)
        .where(
            task.c.owner_issuer == owner.owner_issuer,
            task.c.owner_subject == owner.owner_subject,
        )
        .order_by(task.c.created_at.asc(), task.c.task_id.asc()),
    ).mappings().all()
    return [task_record_from_row(row) for row in rows]


def get_owner_task(
    *,
    db_session: Session,
    owner: AuthenticatedSession,
    task_id: str,
) -> TaskRecord | None:
    """Return one owner-scoped task if it exists."""

    row = db_session.execute(
        select(task).where(
            task.c.owner_issuer == owner.owner_issuer,
            task.c.owner_subject == owner.owner_subject,
            task.c.task_id == task_id,
        ),
    ).mappings().first()
    if row is None:
        return None
    return task_record_from_row(row)


def create_owner_task(
    *,
    db_session: Session,
    owner: AuthenticatedSession,
    task_id: str,
    title: str,
) -> TaskRecord:
    """Create an incomplete task after a durable commit.

    Retried requests with the same owner, id, and normalized title return the
    existing task in its current state. Reusing an id for a different title is
    rejected without changing the stored row.
    """

    existing_task = get_owner_task(
        db_session=db_session,
        owner=owner,
        task_id=task_id,
    )
    if existing_task is not None:
        if existing_task.title != title:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Task id already exists for a different title.",
            )
        return existing_task

    now = utc_now()
    try:
        db_session.execute(
            task.insert().values(
                task_id=task_id,
                owner_issuer=owner.owner_issuer,
                owner_subject=owner.owner_subject,
                title=title,
                completed=False,
                created_at=now,
                updated_at=now,
            ),
        )
        db_session.commit()
    except IntegrityError as exc:
        db_session.rollback()
        replayed_task = get_owner_task(
            db_session=db_session,
            owner=owner,
            task_id=task_id,
        )
        if replayed_task is not None and replayed_task.title == title:
            return replayed_task
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Task id already exists for a different title.",
        ) from exc
    except SQLAlchemyError:
        db_session.rollback()
        raise

    saved_task = get_owner_task(
        db_session=db_session,
        owner=owner,
        task_id=task_id,
    )
    if saved_task is None:
        raise RuntimeError("Task commit completed but the task was not found.")
    return saved_task


def set_owner_task_completion(
    *,
    db_session: Session,
    owner: AuthenticatedSession,
    task_id: str,
    completed: bool,
) -> TaskRecord | None:
    """Set completion for one owned task."""

    try:
        result = db_session.execute(
            update(task)
            .where(
                task.c.owner_issuer == owner.owner_issuer,
                task.c.owner_subject == owner.owner_subject,
                task.c.task_id == task_id,
            )
            .values(completed=completed, updated_at=utc_now())
            .returning(task),
        ).mappings().first()
        if result is None:
            return None
        db_session.commit()
    except SQLAlchemyError:
        db_session.rollback()
        raise

    return task_record_from_row(result)
