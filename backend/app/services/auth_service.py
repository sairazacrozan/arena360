"""Authentication service: registration, Argon2id verification, JWT + refresh sessions, rate limiting."""
from collections import deque
from datetime import datetime, timedelta, timezone
from threading import Lock
import time
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    EntranceGate,
    RefreshSession,
    Ticket,
    TicketGateEligibility,
    User,
    Venue,
)
from app.schemas.auth import (
    AuthTokenResponse,
    DemoAccountSummarySchema,
    DemoAccountsResponse,
    LoginRequest,
    RegisterRequest,
    UserProfileSchema,
)
from app.security import (
    LOCAL_DEV_ENVIRONMENTS,
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)

REFRESH_COOKIE_NAME = "arena360_refresh_token"
CSRF_COOKIE_NAME = "arena360_csrf_token"

MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300.0


class LoginRateLimiter:
    """Thread-safe sliding-window login failure limiter."""

    def __init__(self, max_attempts: int = MAX_LOGIN_ATTEMPTS, window_seconds: float = LOGIN_WINDOW_SECONDS):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._failures.get(key)
            if not q:
                return
            while q and now - q[0] > self.window_seconds:
                q.popleft()
            if len(q) >= self.max_attempts:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many failed login attempts. Please wait a few minutes before trying again.",
                )

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._failures.setdefault(key, deque())
            while q and now - q[0] > self.window_seconds:
                q.popleft()
            q.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


_login_limiter = LoginRateLimiter()


def reset_login_rate_limiter() -> None:
    """Exposed for deterministic unit/API test setup."""
    with _login_limiter._lock:
        _login_limiter._failures.clear()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid email address.",
        )
    return cleaned


def _issue_session_tokens(db: Session, user: User) -> tuple[AuthTokenResponse, str]:
    settings = get_settings()
    now = _utc_now()
    access_token, expires_in = create_access_token(user)
    raw_refresh = generate_opaque_token(32)
    csrf_token = generate_opaque_token(20)
    session = RefreshSession(
        id=f"ses-{uuid.uuid4().hex[:12]}",
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        expires_at=now + timedelta(days=settings.jwt_refresh_token_expire_days),
    )
    db.add(session)
    db.commit()
    db.refresh(user)
    return (
        AuthTokenResponse(
            access_token=access_token,
            expires_in=expires_in,
            csrf_token=csrf_token,
            user=UserProfileSchema.model_validate(user),
        ),
        raw_refresh,
    )


def register_visitor(db: Session, payload: RegisterRequest) -> tuple[AuthTokenResponse, str]:
    if payload.role is not None and payload.role.strip().lower() != "visitor":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is restricted to visitor accounts.",
        )

    email = _normalize_email(payload.email)
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in.",
        )

    venue = db.scalar(select(Venue).where(Venue.id == payload.venue_id))
    if venue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Venue '{payload.venue_id}' was not found.",
        )

    now = _utc_now()
    user_id = f"usr-{uuid.uuid4().hex[:10]}"
    user = User(
        id=user_id,
        venue_id=venue.id,
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip(),
        role="visitor",
        membership_tier="Visitor Pass",
        is_active=True,
        last_login_at=now,
        is_demo=False,
    )
    db.add(user)
    db.flush()

    # Issue a valid starter digital pass at their selected venue so they can enter via GateFlow
    venue_prefix = "".join(ch for ch in venue.id.upper() if ch.isalpha())[:3] or "VNU"
    ticket_id = f"tkt-{uuid.uuid4().hex[:8]}"
    pass_code = f"A360-{venue_prefix}-{uuid.uuid4().hex[:6].upper()}"
    ticket = Ticket(
        id=ticket_id,
        venue_id=venue.id,
        user_id=user.id,
        pass_code=pass_code,
        qr_token=generate_opaque_token(24),
        title=f"{venue.name} Entry Pass",
        subtitle=venue.event_title,
        tier="Visitor Digital Pass",
        holder_name=user.display_name,
        valid_zone="General Concourse & Visitor Zones",
        date_display="Active Today & Event Window",
        location_meta=f"{venue.type_label} · General Access",
        status="Active Pass",
        requires_accessible=payload.requires_accessible,
        valid_from=now - timedelta(hours=2),
        valid_until=now + timedelta(days=3),
        entry_status="unused",
        is_demo=False,
    )
    db.add(ticket)
    db.flush()

    gates = list(
        db.scalars(
            select(EntranceGate)
            .where(EntranceGate.venue_id == venue.id)
            .order_by(EntranceGate.id.asc())
        )
    )
    for idx, gate in enumerate(gates):
        eligible = True if len(gates) <= 1 else (gate.operating_status != "Restricted" and idx < len(gates) - 1 or gate.is_accessible)
        db.add(
            TicketGateEligibility(
                venue_id=venue.id,
                ticket_id=ticket.id,
                gate_id=gate.id,
                is_eligible=eligible,
            )
        )

    return _issue_session_tokens(db, user)


def login_user(
    db: Session,
    payload: LoginRequest,
    client_ip: str = "local",
) -> tuple[AuthTokenResponse, str]:
    from app.services import redis_service

    email = _normalize_email(payload.email)
    limiter_key = f"{email}:{client_ip}"
    redis_blocked = redis_service.sync_check_login_rate_limit(limiter_key)
    if redis_blocked is True:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait a few minutes before trying again.",
        )
    if redis_blocked is None:
        _login_limiter.check(limiter_key)

    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        redis_service.sync_record_login_failure(limiter_key)
        _login_limiter.record_failure(limiter_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    redis_service.sync_reset_login_rate_limit(limiter_key)
    _login_limiter.reset(limiter_key)
    user.last_login_at = _utc_now()
    return _issue_session_tokens(db, user)


def refresh_user_session(
    db: Session,
    raw_refresh_token: str | None,
    csrf_cookie: str | None,
    csrf_header: str | None,
) -> tuple[AuthTokenResponse, str]:
    if not raw_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No active refresh session found. Please sign in.",
        )
    if not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed for session renewal.",
        )

    token_hash = hash_refresh_token(raw_refresh_token)
    session = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
    now = _utc_now()
    if session is None or session.revoked_at is not None or _as_utc(session.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session expired or revoked. Please sign in again.",
        )

    user = db.scalar(select(User).where(User.id == session.user_id))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive.",
        )

    session.revoked_at = now
    return _issue_session_tokens(db, user)


def logout_user(
    db: Session,
    raw_refresh_token: str | None,
    csrf_cookie: str | None,
    csrf_header: str | None,
) -> None:
    if not raw_refresh_token:
        return
    if csrf_cookie and csrf_header != csrf_cookie:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed for logout.",
        )
    token_hash = hash_refresh_token(raw_refresh_token)
    session = db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_hash))
    if session is not None and session.revoked_at is None:
        session.revoked_at = _utc_now()
        db.commit()


def get_demo_accounts(db: Session) -> DemoAccountsResponse:
    settings = get_settings()
    if settings.environment.lower() not in LOCAL_DEV_ENVIRONMENTS or not settings.enable_demo_mutations:
        return DemoAccountsResponse(enabled=False, environment=settings.environment, accounts=[])

    venues_map = {v.id: v.name for v in db.scalars(select(Venue))}
    users = list(
        db.scalars(
            select(User)
            .where(User.is_demo.is_(True), User.email.is_not(None), User.is_active.is_(True))
            .order_by(User.venue_id.asc(), User.role.asc(), User.id.asc())
        )
    )
    accounts = [
        DemoAccountSummarySchema(
            id=u.id,
            email=u.email or "",
            display_name=u.display_name,
            role=u.role,
            venue_id=u.venue_id,
            venue_name=venues_map.get(u.venue_id, u.venue_id),
            vendor_id=u.vendor_id,
            runner_id=u.runner_id,
            hint=f"{u.role.replace('_', ' ').title()} · {venues_map.get(u.venue_id, u.venue_id)}",
        )
        for u in users
    ]
    return DemoAccountsResponse(enabled=True, environment=settings.environment, accounts=accounts)
