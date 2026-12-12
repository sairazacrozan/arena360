"""Authentication, Argon2id password hashing, JWT verification, and RBAC guards.

Never trusts arbitrary X-Demo-Role or X-Demo-Actor-Id headers. Protected routes
require a signed, unexpired Bearer JWT verified against the active user record.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import uuid
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import User

ALLOWED_ROLES = {"visitor", "vendor", "runner", "admin", "gate_staff"}
LOCAL_DEV_ENVIRONMENTS = {"development", "dev", "test", "local"}

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=19456,
    parallelism=1,
    type=Type.ID,
)

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    email: str | None
    display_name: str
    role: str
    venue_id: str
    vendor_id: str | None
    runner_id: str | None
    membership_tier: str

    @property
    def actor_id(self) -> str:
        if self.role == "vendor" and self.vendor_id:
            return self.vendor_id
        if self.role == "runner" and self.runner_id:
            return self.runner_id
        return self.user_id


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    try:
        return bool(_password_hasher.verify(password_hash, plain_password))
    except (VerifyMismatchError, InvalidHashError):
        return False


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_opaque_token(nbytes: int = 24) -> str:
    return secrets.token_urlsafe(nbytes)


def create_access_token(user: User, expires_delta: timedelta | None = None) -> tuple[str, int]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.jwt_access_token_expire_minutes)
    exp = now + delta
    payload = {
        "sub": user.id,
        "role": user.role,
        "venue_id": user.venue_id,
        "vendor_id": user.vendor_id,
        "runner_id": user.runner_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    token = jwt.encode(
        payload,
        settings.effective_jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    return token, max(1, int(delta.total_seconds()))


def _authenticate_token(token: str, db: Session) -> AuthenticatedUser:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.effective_jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub", "role", "venue_id", "type"]},
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token is invalid or has expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = str(payload["sub"])
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active or user.role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated account is inactive or no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthenticatedUser(
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        venue_id=user.venue_id,
        vendor_id=user.vendor_id,
        runner_id=user.runner_id,
        membership_tier=user.membership_tier,
    )


def require_authenticated_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _authenticate_token(credentials.credentials, db)


def get_optional_authenticated_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthenticatedUser | None:
    if credentials is None or not credentials.credentials:
        return None
    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unsupported authorization scheme.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _authenticate_token(credentials.credentials, db)


def require_admin_actor(
    actor: AuthenticatedUser = Depends(require_authenticated_actor),
) -> AuthenticatedUser:
    if actor.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role is required for this action.",
        )
    return actor


def require_demo_simulation_admin(
    actor: AuthenticatedUser = Depends(require_admin_actor),
) -> AuthenticatedUser:
    settings = get_settings()
    if settings.environment.lower() not in LOCAL_DEV_ENVIRONMENTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demonstration simulation controls are disabled in public/production deployments.",
        )
    if not settings.enable_demo_mutations:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demonstration mutations are disabled by configuration (ENABLE_DEMO_MUTATIONS=false).",
        )
    return actor
