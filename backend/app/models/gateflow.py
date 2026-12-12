from datetime import datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.shared import utc_now


class EntranceGate(Base):
    __tablename__ = "entrance_gates"
    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_entrance_gates_id_venue"),
        CheckConstraint(
            "operating_status IN ('Optimal', 'Moderate', 'Busy', 'High Load', 'Closed', 'Restricted')",
            name="ck_gates_status",
        ),
        CheckConstraint("queue_length >= 0", name="ck_gates_queue_nonneg"),
        CheckConstraint("wait_minutes >= 0", name="ck_gates_wait_nonneg"),
        CheckConstraint("processing_rate_per_min >= 0", name="ck_gates_rate_nonneg"),
        CheckConstraint("processing_rate_per_counter >= 0", name="ck_gates_counter_rate_nonneg"),
        CheckConstraint("estimated_arrival_rate >= 0", name="ck_gates_arrival_rate_nonneg"),
        CheckConstraint("queue_capacity >= 1", name="ck_gates_queue_capacity_pos"),
        CheckConstraint("walk_time_mins >= 0", name="ck_gates_walk_time_nonneg"),
        CheckConstraint("total_counters >= 1", name="ck_gates_total_counters_pos"),
        CheckConstraint("open_counters >= 0 AND open_counters <= total_counters", name="ck_gates_open_counters_bounds"),
        Index("ix_entrance_gates_venue_status", "venue_id", "operating_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    short_name: Mapped[str] = mapped_column(String(48), nullable=False)
    zone: Mapped[str] = mapped_column(String(120), nullable=False)
    operating_status: Mapped[str] = mapped_column(String(32), nullable=False, default="Optimal")
    queue_length: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wait_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processing_rate_per_min: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    processing_rate_per_counter: Mapped[float] = mapped_column(Float, nullable=False, default=6.0)
    estimated_arrival_rate: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    queue_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    walk_time_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    open_counters: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    total_counters: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_accessible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    accessibility_detail: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    directions: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    map_x: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    map_y: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    is_recommended: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    telemetry_source: Mapped[str] = mapped_column(String(48), nullable=False, default="simulated_demo")
    last_telemetry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    venue = relationship("Venue", back_populates="gates")


class GateQueueSnapshot(Base):
    __tablename__ = "gate_queue_snapshots"
    __table_args__ = (
        ForeignKeyConstraint(
            ["gate_id", "venue_id"],
            ["entrance_gates.id", "entrance_gates.venue_id"],
            ondelete="CASCADE",
            name="fk_snapshot_gate_same_venue",
        ),
        CheckConstraint("queue_length >= 0", name="ck_snapshot_queue_nonneg"),
        CheckConstraint("estimated_wait_minutes >= 0", name="ck_snapshot_wait_nonneg"),
        CheckConstraint("processing_rate_per_min >= 0", name="ck_snapshot_rate_nonneg"),
        CheckConstraint("arrival_rate_per_min >= 0", name="ck_snapshot_arrival_nonneg"),
        CheckConstraint("active_counters >= 0", name="ck_snapshot_counters_nonneg"),
        Index("ix_snapshots_venue_recorded", "venue_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    gate_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    queue_length: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_wait_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    processing_rate_per_min: Mapped[int] = mapped_column(Integer, nullable=False)
    arrival_rate_per_min: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    active_counters: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    telemetry_source: Mapped[str] = mapped_column(String(48), nullable=False, default="simulated_demo")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class GateRedistributionAllocation(Base):
    __tablename__ = "gate_redistribution_allocations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["gate_id", "venue_id"],
            ["entrance_gates.id", "entrance_gates.venue_id"],
            ondelete="CASCADE",
            name="fk_allocation_gate_same_venue",
        ),
        CheckConstraint("allocated_visitors >= 1", name="ck_allocation_visitors_pos"),
        Index("ix_allocations_gate_expires", "gate_id", "expires_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    gate_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    ticket_id: Mapped[str | None] = mapped_column(ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True)
    allocated_visitors: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_tickets_id_venue"),
        CheckConstraint(
            "entry_status IN ('unused', 'used', 'revoked', 'expired')",
            name="ck_tickets_entry_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pass_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    qr_token: Mapped[str | None] = mapped_column(String(96), unique=True, nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(160), nullable=False)
    tier: Mapped[str] = mapped_column(String(80), nullable=False)
    holder_name: Mapped[str] = mapped_column(String(120), nullable=False)
    valid_zone: Mapped[str] = mapped_column(String(120), nullable=False)
    date_display: Mapped[str] = mapped_column(String(80), nullable=False)
    location_meta: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Sample Pass")
    requires_accessible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    entry_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unused")
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    validated_gate_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    validated_by_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class TicketValidationLog(Base):
    __tablename__ = "ticket_validation_logs"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('valid', 'already_used', 'wrong_gate', 'invalid_or_expired', 'wrong_venue', 'gate_unavailable')",
            name="ck_ticket_validation_outcome",
        ),
        Index("ix_ticket_validation_venue_time", "venue_id", "validated_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    ticket_id: Mapped[str | None] = mapped_column(ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True, index=True)
    submitted_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    gate_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    staff_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    validated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class TicketGateEligibility(Base):
    __tablename__ = "ticket_gate_eligibilities"
    __table_args__ = (
        UniqueConstraint("ticket_id", "gate_id", name="uq_ticket_gate_pair"),
        ForeignKeyConstraint(
            ["ticket_id", "venue_id"],
            ["tickets.id", "tickets.venue_id"],
            ondelete="CASCADE",
            name="fk_tge_ticket_same_venue",
        ),
        ForeignKeyConstraint(
            ["gate_id", "venue_id"],
            ["entrance_gates.id", "entrance_gates.venue_id"],
            ondelete="CASCADE",
            name="fk_tge_gate_same_venue",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    venue_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    ticket_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    gate_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class CongestionAlert(Base):
    __tablename__ = "congestion_alerts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["gate_id", "venue_id"],
            ["entrance_gates.id", "entrance_gates.venue_id"],
            ondelete="SET NULL",
            name="fk_alert_gate_same_venue",
        ),
        CheckConstraint(
            "severity IN ('Normal', 'Rising Queue', 'High Load', 'Critical')",
            name="ck_alert_severity",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    gate_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(40), nullable=False, default="congestion")
    dedup_key: Mapped[str | None] = mapped_column(String(96), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="Rising Queue")
    detail: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp_label: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
