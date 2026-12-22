"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
import secrets
from pathlib import Path
from urllib.parse import parse_qs
from uuid import UUID

from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from api.db import (
    bootstrap_schema,
    get_db_session,
    task,
    validate_runtime_configuration,
)
from api.identity import router as identity_router
from api.preview_access import router as preview_router
from api.sessions import (
    AuthenticatedSession,
    clear_session_cookie,
    invalidate_session,
    require_csrf_session,
    require_session,
    utc_now,
    verify_csrf_token,
)

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

app = FastAPI(title="Simple To-Do List API", docs_url=None, redoc_url=None)
app.include_router(preview_router)
app.include_router(identity_router)


@app.middleware("http")
async def no_store_for_protected_routes(request, call_next):
    """Prevent session-bearing API responses from being cached."""

    response = await call_next(request)
    if request.url.path.startswith(("/api/v1/", "/api/preview/", "/auth/")):
        response.headers["Cache-Control"] = "no-store"
    return response


class HealthResponse(BaseModel):
    """Health response contract."""

    status: str


class SessionResponse(BaseModel):
    """Safe session bootstrap response."""

    displayName: str | None
    csrfToken: str


class TaskResponse(BaseModel):
    """Owner-scoped task returned to the React client."""

    id: str
    title: str
    completed: bool


class TaskCreateRequest(BaseModel):
    """Retry-safe task creation request."""

    id: str = Field(min_length=36, max_length=36)
    title: str = Field(min_length=1, max_length=255)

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

    completed: bool


def task_response(row) -> TaskResponse:
    """Convert a database task row into the public task contract."""

    return TaskResponse(
        id=row["task_id"],
        title=row["title"],
        completed=row["completed"],
    )


@app.on_event("startup")
def on_startup() -> None:
    """Validate runtime mode and prepare the empty schema."""

    validate_runtime_configuration()
    bootstrap_schema()


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Return a minimal health payload for BuildIQ preview checks."""

    return HealthResponse(status="ok")


@app.get("/api/v1/session", response_model=SessionResponse)
def get_session(
    response: Response,
    active_session: AuthenticatedSession = Depends(require_session),
) -> SessionResponse:
    """Return a safe display label and an in-memory CSRF token."""

    response.headers["Cache-Control"] = "no-store"
    return SessionResponse(
        displayName=active_session.display_label,
        csrfToken=active_session.csrf_token,
    )


@app.get("/api/v1/tasks", response_model=list[TaskResponse])
def list_tasks(
    active_session: AuthenticatedSession = Depends(require_session),
    db_session: Session = Depends(get_db_session),
) -> list[TaskResponse]:
    """List tasks owned by the authenticated account."""

    rows = db_session.execute(
        select(task)
        .where(
            task.c.owner_issuer == active_session.owner_issuer,
            task.c.owner_subject == active_session.owner_subject,
        )
        .order_by(task.c.created_at.asc(), task.c.task_id.asc()),
    ).mappings().all()
    return [task_response(row) for row in rows]


@app.post(
    "/api/v1/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    payload: TaskCreateRequest,
    active_session: AuthenticatedSession = Depends(require_csrf_session),
    db_session: Session = Depends(get_db_session),
) -> TaskResponse:
    """Create an incomplete task without duplicating retried requests."""

    existing_task = db_session.execute(
        select(task).where(
            task.c.owner_issuer == active_session.owner_issuer,
            task.c.owner_subject == active_session.owner_subject,
            task.c.task_id == payload.id,
        ),
    ).mappings().first()
    if existing_task is not None:
        if existing_task["title"] != payload.title:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Task id already exists for a different title.",
            )
        return task_response(existing_task)

    now = utc_now()
    db_session.execute(
        task.insert().values(
            task_id=payload.id,
            owner_issuer=active_session.owner_issuer,
            owner_subject=active_session.owner_subject,
            title=payload.title,
            completed=False,
            created_at=now,
            updated_at=now,
        ),
    )
    saved_task = db_session.execute(
        select(task).where(
            task.c.owner_issuer == active_session.owner_issuer,
            task.c.owner_subject == active_session.owner_subject,
            task.c.task_id == payload.id,
        ),
    ).mappings().one()
    return task_response(saved_task)


@app.patch("/api/v1/tasks/{task_id}", response_model=TaskResponse)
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

    result = db_session.execute(
        update(task)
        .where(
            task.c.owner_issuer == active_session.owner_issuer,
            task.c.owner_subject == active_session.owner_subject,
            task.c.task_id == task_id,
        )
        .values(completed=payload.completed, updated_at=utc_now())
        .returning(task),
    ).mappings().first()
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task was not found.",
        )
    return task_response(result)


@app.post("/auth/logout")
async def logout(
    request: Request,
    x_csrf_token: str | None = Header(default=None),
    active_session: AuthenticatedSession = Depends(require_session),
    db_session: Session = Depends(get_db_session),
) -> Response:
    """Invalidate the session after CSRF and redirect to welcome."""

    submitted_token = x_csrf_token
    if submitted_token is None:
        form_values = parse_qs((await request.body()).decode("utf-8"))
        submitted_token = form_values.get("csrfToken", [None])[0]

    verify_csrf_token(active_session, submitted_token)
    response = RedirectResponse(
        url="/?signedOut=1",
        status_code=status.HTTP_303_SEE_OTHER,
    )
    response.headers["Cache-Control"] = "no-store"
    invalidate_session(db_session, active_session.handle_hash)
    clear_session_cookie(response)
    request_id = request.headers.get("X-Request-ID") or secrets.token_urlsafe(
        12,
    )
    logging.getLogger("api.identity").info(
        "identity_outcome",
        extra={
            "request_id": request_id[:96],
            "outcome": "signed_out",
            "reason": "user_requested",
        },
    )
    return response


if FRONTEND_DIST.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST / "assets"),
        name="assets",
    )


@app.get(
    "/{full_path:path}",
    response_class=HTMLResponse,
    response_model=None,
)
def react_shell(full_path: str) -> FileResponse | HTMLResponse:
    """Serve the built React app without swallowing API or auth routes."""

    if full_path.startswith(("api/", "auth/")):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)

    index_path = FRONTEND_DIST / "index.html"
    if index_path.exists():
        return FileResponse(index_path)

    return HTMLResponse(
        "<!doctype html><html><body><div id=\"root\">"
        "Simple To-Do List</div></body></html>",
    )
