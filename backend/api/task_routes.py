"""Task API routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictStr,
    field_validator,
)
from sqlalchemy.orm import Session

from api.db import get_db_session
from api.sessions import (
    AuthenticatedSession,
    require_csrf_session,
    require_session,
)
from api.task_store import (
    TaskRecord,
    create_owner_task,
    list_owner_tasks,
    set_owner_task_completion,
)

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


class TaskResponse(BaseModel):
    """Owner-scoped task returned to the React client."""

    id: str
    title: str
    completed: bool


class TaskCreateRequest(BaseModel):
    """Retry-safe task creation request."""

    id: StrictStr = Field(min_length=36, max_length=36)
    title: StrictStr = Field(min_length=1, max_length=255)

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    @field_validator("id")
    @classmethod
    def validate_task_id(cls, value: str) -> str:
        """Require UUID-form task identifiers encoded as strings."""

        try:
            UUID(value)
        except ValueError as exc:
            raise ValueError("Task id must be a UUID string.") from exc
        return value

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        """Reject whitespace-only titles and store the trimmed title."""

        title = value.strip()
        if title == "":
            raise ValueError("Task title is required.")
        return title


class TaskPatchRequest(BaseModel):
    """Completion update request."""

    completed: StrictBool

    model_config = ConfigDict(extra="forbid")


def _task_response(record: TaskRecord) -> TaskResponse:
    return TaskResponse(
        id=record.id,
        title=record.title,
        completed=record.completed,
    )


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    active_session: AuthenticatedSession = Depends(require_session),
    db_session: Session = Depends(get_db_session),
) -> list[TaskResponse]:
    """List tasks owned by the authenticated account."""

    records = list_owner_tasks(
        db_session=db_session,
        owner=active_session,
    )
    return [_task_response(record) for record in records]


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    payload: TaskCreateRequest,
    active_session: AuthenticatedSession = Depends(require_csrf_session),
    db_session: Session = Depends(get_db_session),
) -> TaskResponse:
    """Create an incomplete task without duplicating retried requests."""

    record = create_owner_task(
        db_session=db_session,
        owner=active_session,
        task_id=payload.id,
        title=payload.title,
    )
    return _task_response(record)


@router.patch("/{task_id}", response_model=TaskResponse)
def set_task_completion(
    task_id: str,
    payload: TaskPatchRequest,
    active_session: AuthenticatedSession = Depends(require_csrf_session),
    db_session: Session = Depends(get_db_session),
) -> TaskResponse:
    """Set completion for one owned task."""

    try:
        UUID(task_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task was not found.",
        ) from exc

    record = set_owner_task_completion(
        db_session=db_session,
        owner=active_session,
        task_id=task_id,
        completed=payload.completed,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task was not found.",
        )
    return _task_response(record)
