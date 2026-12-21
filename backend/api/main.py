"""FastAPI application entrypoint."""

from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.db import (
    bootstrap_schema,
    get_db_session,
    validate_runtime_configuration,
)
from api.preview_access import router as preview_router
from api.sessions import (
    AuthenticatedSession,
    clear_session_cookie,
    invalidate_session,
    require_csrf_session,
    require_session,
)

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

app = FastAPI(title="Simple To-Do List API", docs_url=None, redoc_url=None)
app.include_router(preview_router)


@app.middleware("http")
async def no_store_for_protected_routes(request, call_next):
    """Prevent session-bearing API responses from being cached."""

    response = await call_next(request)
    if request.url.path.startswith(("/api/v1/", "/auth/")):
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


@app.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    active_session: AuthenticatedSession = Depends(require_csrf_session),
    db_session: Session = Depends(get_db_session),
) -> Response:
    """Invalidate the current server-side session and clear the cookie."""

    response.headers["Cache-Control"] = "no-store"
    invalidate_session(db_session, active_session.handle_hash)
    clear_session_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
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
