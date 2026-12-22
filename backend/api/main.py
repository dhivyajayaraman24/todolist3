"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
import secrets
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.db import (
    bootstrap_schema,
    get_db_session,
    validate_runtime_configuration,
)
from api.identity import router as identity_router
from api.preview_access import router as preview_router
from api.sessions import (
    AuthenticatedSession,
    clear_session_cookie,
    invalidate_session,
    require_session,
    verify_csrf_token,
)
from api.task_routes import router as task_router

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

app = FastAPI(title="Simple To-Do List API", docs_url=None, redoc_url=None)
app.include_router(preview_router)
app.include_router(identity_router)
app.include_router(task_router)


@app.middleware("http")
async def no_store_for_protected_routes(request, call_next):
    """Prevent session-bearing API responses from being cached."""

    response = await call_next(request)
    if request.url.path.startswith(("/api/v1/", "/api/preview/", "/auth/")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> Response:
    """Return validation failures without reflecting submitted values."""

    safe_errors = []
    for error in exc.errors():
        safe_errors.append(
            {
                "loc": error.get("loc", []),
                "msg": error.get("msg", "Invalid input."),
                "type": error.get("type", "value_error"),
            },
        )
    response = JSONResponse(
        content={"detail": safe_errors},
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
    )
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
