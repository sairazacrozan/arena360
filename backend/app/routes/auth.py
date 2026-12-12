from fastapi import APIRouter, Cookie, Depends, Header, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User
from app.schemas.auth import (
    AuthTokenResponse,
    DemoAccountsResponse,
    LoginRequest,
    RegisterRequest,
    UserProfileSchema,
)
from app.security import AuthenticatedUser, require_authenticated_actor
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_auth_cookies(response: Response, raw_refresh: str, csrf_token: str) -> None:
    settings = get_settings()
    max_age = settings.jwt_refresh_token_expire_days * 86400
    response.set_cookie(
        key=auth_service.REFRESH_COOKIE_NAME,
        value=raw_refresh,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=max_age,
        path="/api/auth",
    )
    response.set_cookie(
        key=auth_service.CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=max_age,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=auth_service.REFRESH_COOKIE_NAME, path="/api/auth")
    response.delete_cookie(key=auth_service.CSRF_COOKIE_NAME, path="/")


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    auth_resp, raw_refresh = auth_service.register_visitor(db, payload)
    _set_auth_cookies(response, raw_refresh, auth_resp.csrf_token)
    return auth_resp


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    client_ip = request.client.host if request.client else "local"
    auth_resp, raw_refresh = auth_service.login_user(db, payload, client_ip=client_ip)
    _set_auth_cookies(response, raw_refresh, auth_resp.csrf_token)
    return auth_resp


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_session(
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=auth_service.REFRESH_COOKIE_NAME),
    csrf_cookie: str | None = Cookie(default=None, alias=auth_service.CSRF_COOKIE_NAME),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    auth_resp, raw_refresh = auth_service.refresh_user_session(
        db, refresh_cookie, csrf_cookie, csrf_header
    )
    _set_auth_cookies(response, raw_refresh, auth_resp.csrf_token)
    return auth_resp


@router.post("/logout")
def logout(
    response: Response,
    refresh_cookie: str | None = Cookie(default=None, alias=auth_service.REFRESH_COOKIE_NAME),
    csrf_cookie: str | None = Cookie(default=None, alias=auth_service.CSRF_COOKIE_NAME),
    csrf_header: str | None = Header(default=None, alias="X-CSRF-Token"),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    auth_service.logout_user(db, refresh_cookie, csrf_cookie, csrf_header)
    _clear_auth_cookies(response)
    return {"message": "You have been signed out."}


@router.get("/me", response_model=UserProfileSchema)
def get_me(
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
    db: Session = Depends(get_db),
) -> UserProfileSchema:
    user = db.scalar(select(User).where(User.id == actor.user_id))
    return UserProfileSchema.model_validate(user)


@router.get("/demo-accounts", response_model=DemoAccountsResponse)
def list_demo_accounts(db: Session = Depends(get_db)) -> DemoAccountsResponse:
    return auth_service.get_demo_accounts(db)
