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
        CheckConstraint(
            "status IN ('Available', 'Filling Fast', 'Full', 'Departed', 'Cancelled', 'Unavailable')",
            name="ck_shuttle_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    route_name: Mapped[str] = mapped_column(String(140), nullable=False)
    pickup_location: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    dropoff_location: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    nearest_gate_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    departure_window: Mapped[str] = mapped_column(String(80), nullable=False)
    departure_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_arrival_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    bay: Mapped[str] = mapped_column(String(80), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    seats_remaining: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    duration_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    is_accessible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    accessibility_detail: Mapped[str] = mapped_column(String(200), nullable=False, default="Standard coach")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Available")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class ShuttleReservation(Base):
    __tablename__ = "shuttle_reservations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["shuttle_id", "venue_id"],
            ["shuttles.id", "shuttles.venue_id"],
            ondelete="CASCADE",
            name="fk_reservation_shuttle_same_venue",
        ),
        UniqueConstraint("user_id", "idempotency_key", name="uq_shuttle_res_user_idem"),
        CheckConstraint("seats_reserved > 0", name="ck_reservation_seats_pos"),
        CheckConstraint(
            "status IN ('Reserved', 'Sample Hold', 'Cancelled')",
            name="ck_shuttle_reservation_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    reservation_reference: Mapped[str | None] = mapped_column(String(48), nullable=True, unique=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    venue_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    shuttle_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    seats_reserved: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    route_name_snapshot: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    departure_window_snapshot: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    requires_accessible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Reserved")
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class ParkingLocation(Base):
    __tablename__ = "parking_locations"
    __table_args__ = (
        CheckConstraint(
            "occupancy_percent >= 0 AND occupancy_percent <= 100",
            name="ck_parking_occupancy_bounds",
        ),
        CheckConstraint("total_spaces > 0", name="ck_parking_total_pos"),
        CheckConstraint(
            "occupied_spaces >= 0 AND occupied_spaces <= total_spaces",
            name="ck_parking_occupied_bounds",
        ),
        CheckConstraint("accessible_total_spaces >= 0", name="ck_parking_acc_total_nonneg"),
        CheckConstraint(
            "accessible_occupied_spaces >= 0 AND accessible_occupied_spaces <= accessible_total_spaces",
            name="ck_parking_acc_occupied_bounds",
        ),
        CheckConstraint("distance_meters >= 0", name="ck_parking_dist_nonneg"),
        CheckConstraint("walking_time_mins >= 0", name="ck_parking_walk_nonneg"),
        CheckConstraint(
            "operating_status IN ('Open', 'Filling Fast', 'Full', 'Closed')",
            name="ck_parking_operating_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_name: Mapped[str] = mapped_column(String(140), nullable=False)
    bay_label: Mapped[str] = mapped_column(String(80), nullable=False)
    total_spaces: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    occupied_spaces: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    accessible_total_spaces: Mapped[int] = mapped_column(Integer, nullable=False, default=16)
    accessible_occupied_spaces: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    nearest_gate_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    distance_meters: Mapped[int] = mapped_column(Integer, nullable=False, default=250)
    walking_time_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    operating_status: Mapped[str] = mapped_column(String(32), nullable=False, default="Open")
    walk_note: Mapped[str] = mapped_column(String(160), nullable=False)
    exit_route: Mapped[str] = mapped_column(String(160), nullable=False)
    occupancy_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    is_sample_user_pin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class ParkingPin(Base):
    __tablename__ = "parking_pins"
    __table_args__ = (
        UniqueConstraint("user_id", "venue_id", name="uq_parking_pin_user_venue"),
        CheckConstraint(
            "location_source IN ('manual', 'browser_gps')",
            name="ck_parking_pin_source",
        ),
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)",
            name="ck_parking_pin_lat",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)",
            name="ck_parking_pin_lng",
        ),
        CheckConstraint(
            "gps_accuracy_meters IS NULL OR gps_accuracy_meters >= 0.0",
            name="ck_parking_pin_acc",
        ),
        Index("ix_parking_pins_user_venue", "user_id", "venue_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    parking_location_id: Mapped[str | None] = mapped_column(
        ForeignKey("parking_locations.id", ondelete="SET NULL"), nullable=True
    )
    area_label: Mapped[str] = mapped_column(String(140), nullable=False)
    floor_level: Mapped[str] = mapped_column(String(48), nullable=False, default="")
    zone_label: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    slot_number: Mapped[str] = mapped_column(String(48), nullable=False, default="")
    notes: Mapped[str] = mapped_column(String(280), nullable=False, default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_source: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
