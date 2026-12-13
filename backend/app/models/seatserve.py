from datetime import datetime
from decimal import Decimal
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base
from app.models.shared import utc_now


class Vendor(Base):
    __tablename__ = "vendors"
    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_vendors_id_venue"),
        CheckConstraint("avg_prep_mins >= 1", name="ck_vendors_prep_pos"),
        CheckConstraint("queue_wait_mins >= 0", name="ck_vendors_queue_nonneg"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    specialty: Mapped[str] = mapped_column(String(160), nullable=False)
    area: Mapped[str] = mapped_column(String(120), nullable=False)
    avg_prep_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    queue_wait_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    venue = relationship("Venue", back_populates="vendors")
    menu_items: Mapped[list["MenuItem"]] = relationship(back_populates="vendor", cascade="all, delete-orphan")


class MenuItem(Base):
    __tablename__ = "menu_items"
    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_menu_items_id_venue"),
        ForeignKeyConstraint(
            ["vendor_id", "venue_id"],
            ["vendors.id", "vendors.venue_id"],
            ondelete="CASCADE",
            name="fk_menu_vendor_same_venue",
        ),
        CheckConstraint("price_inr >= 0", name="ck_menu_price_nonneg"),
        CheckConstraint("prep_time_mins >= 1", name="ck_menu_prep_pos"),
        CheckConstraint("stock_quantity >= 0", name="ck_menu_stock_nonneg"),
        Index("ix_menu_items_vendor_category", "vendor_id", "category"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    vendor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    price_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    prep_time_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    dietary_label: Mapped[str] = mapped_column(String(64), nullable=False, default="Standard")
    image_key: Mapped[str] = mapped_column(String(64), nullable=False, default="food-bowl-wrap")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    stock_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    vendor: Mapped["Vendor"] = relationship(back_populates="menu_items")


class DeliveryLocation(Base):
    __tablename__ = "delivery_locations"
    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_delivery_locations_id_venue"),
        CheckConstraint(
            "location_type IN ('seat', 'table', 'cabana', 'lounger', 'delivery_zone')",
            name="ck_delivery_location_type",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    location_type: Mapped[str] = mapped_column(String(32), nullable=False)
    type_label: Mapped[str] = mapped_column(String(48), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    short_label: Mapped[str] = mapped_column(String(80), nullable=False)
    runner_note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    qr_code_ref: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    venue = relationship("Venue", back_populates="delivery_locations")


class FoodOrder(Base):
    __tablename__ = "food_orders"
    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_food_orders_id_venue"),
        ForeignKeyConstraint(
            ["vendor_id", "venue_id"],
            ["vendors.id", "vendors.venue_id"],
            ondelete="RESTRICT",
            name="fk_order_vendor_same_venue",
        ),
        ForeignKeyConstraint(
            ["delivery_location_id", "venue_id"],
            ["delivery_locations.id", "delivery_locations.venue_id"],
            ondelete="RESTRICT",
            name="fk_order_location_same_venue",
        ),
        CheckConstraint(
            "delivery_mode IN ('immediate', 'scheduled')",
            name="ck_order_delivery_mode",
        ),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'preparing', 'ready', 'on_the_way', 'delivered', 'cancelled')",
            name="ck_order_status",
        ),
        CheckConstraint("total_inr >= 0", name="ck_order_total_nonneg"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_orders_user_idempotency"),
        UniqueConstraint(
            "user_id",
            "vendor_id",
            "checkout_idempotency_key",
            name="uq_orders_user_vendor_checkout_idem",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    order_reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    checkout_reference: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    checkout_idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    vendor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    delivery_location_id: Mapped[str] = mapped_column(String(64), nullable=False)
    delivery_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="immediate")
    scheduled_for_label: Mapped[str] = mapped_column(String(64), nullable=False, default="Now")
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    total_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    customer_note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    preparing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    out_for_delivery_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["order_id", "venue_id"],
            ["food_orders.id", "food_orders.venue_id"],
            ondelete="CASCADE",
            name="fk_order_item_order_same_venue",
        ),
        ForeignKeyConstraint(
            ["menu_item_id", "venue_id"],
            ["menu_items.id", "menu_items.venue_id"],
            ondelete="RESTRICT",
            name="fk_order_item_menu_same_venue",
        ),
        CheckConstraint("quantity > 0", name="ck_order_item_qty_pos"),
        CheckConstraint("unit_price_inr >= 0", name="ck_order_item_price_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    venue_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    order_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    menu_item_id: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)


class DeliveryRunner(Base):
    __tablename__ = "delivery_runners"
    __table_args__ = (
        UniqueConstraint("id", "venue_id", name="uq_runners_id_venue"),
        CheckConstraint(
            "status IN ('available', 'delivering', 'offline')",
            name="ck_runner_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(ForeignKey("venues.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="available")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["order_id", "venue_id"],
            ["food_orders.id", "food_orders.venue_id"],
            ondelete="CASCADE",
            name="fk_delivery_order_same_venue",
        ),
        ForeignKeyConstraint(
            ["runner_id", "venue_id"],
            ["delivery_runners.id", "delivery_runners.venue_id"],
            ondelete="SET NULL",
            name="fk_delivery_runner_same_venue",
        ),
        CheckConstraint("estimated_walk_mins >= 0", name="ck_delivery_walk_nonneg"),
        CheckConstraint(
            "status IN ('ready_for_pickup', 'en_route', 'delivered')",
            name="ck_delivery_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    venue_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    order_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    runner_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    estimated_walk_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ready_for_pickup")
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
