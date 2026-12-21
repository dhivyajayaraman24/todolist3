"""BuildIQ preview-only access routes."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.db import (
    Settings,
    app_user,
    get_db_session,
    preview_access_is_allowed,
)
from api.sessions import (
    PREVIEW_ISSUER,
    create_server_session,
    verify_password,
)

router = APIRouter(prefix="/api/preview", tags=["preview"])


class PreviewLoginRequest(BaseModel):
    """Preview login request body."""

    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class PreviewCredentialsResponse(BaseModel):
    """Flag-gated credentials response for BuildIQ preview tooling."""

    email: str
    role: str
    password: str


def require_preview_enabled() -> None:
    """Deny preview credential flows unless explicitly enabled."""

    if not preview_access_is_allowed():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)


@router.post("/login", status_code=status.HTTP_204_NO_CONTENT)
def preview_login(
    payload: PreviewLoginRequest,
    request: Request,
    response: Response,
    db_session: Session = Depends(get_db_session),
) -> Response:
    """Authenticate a seeded preview account and create an app session."""

    require_preview_enabled()
    email = payload.email.strip().lower()
    row = db_session.execute(
        select(app_user).where(
            app_user.c.owner_issuer == PREVIEW_ISSUER,
            app_user.c.owner_subject == email,
        ),
    ).mappings().first()
    is_valid_password = row is not None and verify_password(
        payload.password,
        row["password_hash"],
    )
    if not is_valid_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign-in was not accepted.",
        )

    create_server_session(
        db_session=db_session,
        response=response,
        request=request,
        owner_issuer=row["owner_issuer"],
        owner_subject=row["owner_subject"],
        display_label=row["display_label"],
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get(
    "/login-credentials",
    response_model=PreviewCredentialsResponse,
)
def preview_login_credentials(
    response: Response,
) -> PreviewCredentialsResponse:
    """Return credentials only when the backend flag enables it."""

    require_preview_enabled()
    settings = Settings()
    if not settings.show_login_credentials:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)

    response.headers["Cache-Control"] = "no-store"
    return PreviewCredentialsResponse(
        email=settings.seed_admin_email,
        role=settings.seed_admin_role,
        password=settings.seed_admin_password,
    )
