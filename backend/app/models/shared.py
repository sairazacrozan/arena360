from datetime import datetime, timezone
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Venue(Base):
    __tablename__ = "venues"
    __table_args__ = (
        CheckConstraint(
            "venue_type IN ('stadium', 'waterpark', 'amusement_park', 'resort', 'event_venue')",
            name="ck_venues_type",
        ),
        CheckConstraint("time_saved_food_mins >= 0", name="ck_venues_food_saved_nonneg"),
        CheckConstraint("time_saved_gate_mins >= 0", name="ck_venues_gate_saved_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    venue_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    type_label: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    event_title: Mapped[str] = mapped_column(String(160), nullable=False)
    event_subtitle: Mapped[str] = mapped_column(String(200), nullable=False)
    hours_display: Mapped[str] = mapped_column(String(120), nullable=False)
    opens_at_ist: Mapped[str] = mapped_column(String(5), nullable=False, default="09:00")
    closes_at_ist: Mapped[str] = mapped_column(String(5), nullable=False, default="23:00")
    countdown_label: Mapped[str] = mapped_column(String(100), nullable=False)
    time_saved_food_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    time_saved_gate_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    users: Mapped[list["User"]] = relationship(back_populates="venue", cascade="all, delete-orphan")
    gates: Mapped[list["EntranceGate"]] = relationship(back_populates="venue", cascade="all, delete-orphan")
    vendors: Mapped[list["Vendor"]] = relationship(back_populates="venue", cascade="all, delete-orphan")
    delivery_locations: Mapped[list["DeliveryLocation"]] = relationship(back_populates="venue", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('visitor', 'admin', 'vendor', 'runner', 'gate_staff')",
            name="ck_users_role",
        ),
        Index("ix_users_venue_role", "venue_id", "role"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(160), unique=True, nullable=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="visitor")
    vendor_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    runner_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    membership_tier: Mapped[str] = mapped_column(String(80), nullable=False, default="Guest")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    venue: Mapped["Venue"] = relationship(back_populates="users")


class RefreshSession(Base):
    __tablename__ = "refresh_sessions"
    __table_args__ = (
        Index("ix_refresh_sessions_user_expires", "user_id", "expires_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'published', 'failed')",
            name="ck_outbox_status",
        ),
        CheckConstraint("attempts >= 0", name="ck_outbox_attempts_nonneg"),
        Index("ix_outbox_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    venue_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    source: Mapped[str] = mapped_column(String(48), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    target_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_vendor_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_runner_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    broadcast_ws: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    invalidate_caches: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
