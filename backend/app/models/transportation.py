from datetime import datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.shared import utc_now


class Shuttle(Base):
    __tablename__ = "shuttles"
    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_shuttles_id_venue"),
        CheckConstraint("capacity > 0", name="ck_shuttle_capacity_pos"),
        CheckConstraint("seats_remaining >= 0 AND seats_remaining <= capacity", name="ck_shuttle_seats_bounds"),
        CheckConstraint("duration_mins > 0", name="ck_shuttle_duration_pos"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    route_name: Mapped[str] = mapped_column(String(140), nullable=False)
    departure_window: Mapped[str] = mapped_column(String(80), nullable=False)
    bay: Mapped[str] = mapped_column(String(80), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    seats_remaining: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    duration_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Available")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class ShuttleReservation(Base):
    __tablename__ = "shuttle_reservations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["shuttle_id", "venue_id"],
            ["shuttles.id", "shuttles.venue_id"],
            ondelete="CASCADE",
            name="fk_reservation_shuttle_same_venue",
        ),
        CheckConstraint("seats_reserved > 0", name="ck_reservation_seats_pos"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    shuttle_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    seats_reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Reserved")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class ParkingLocation(Base):
    __tablename__ = "parking_locations"
    __table_args__ = (
        CheckConstraint(
            "occupancy_percent >= 0 AND occupancy_percent <= 100",
            name="ck_parking_occupancy_bounds",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_name: Mapped[str] = mapped_column(String(140), nullable=False)
    bay_label: Mapped[str] = mapped_column(String(80), nullable=False)
    walk_note: Mapped[str] = mapped_column(String(160), nullable=False)
    exit_route: Mapped[str] = mapped_column(String(160), nullable=False)
    occupancy_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    is_sample_user_pin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
