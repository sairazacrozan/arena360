"""m9_parking_pins_stock_outbox

Revision ID: 9c7e4a2b10f8
Revises: f3a9c1b28e40
Create Date: 2026-12-13 11:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "9c7e4a2b10f8"
down_revision: Union[str, Sequence[str], None] = "f3a9c1b28e40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("menu_items") as batch_op:
        batch_op.add_column(
            sa.Column("stock_quantity", sa.Integer(), nullable=False, server_default="40")
        )
        batch_op.create_check_constraint("ck_menu_stock_nonneg", "stock_quantity >= 0")

    op.create_table(
        "parking_pins",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("venue_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("parking_location_id", sa.String(length=64), nullable=True),
        sa.Column("area_label", sa.String(length=140), nullable=False),
        sa.Column("floor_level", sa.String(length=48), nullable=False, server_default=""),
        sa.Column("zone_label", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("slot_number", sa.String(length=48), nullable=False, server_default=""),
        sa.Column("notes", sa.String(length=280), nullable=False, server_default=""),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("gps_accuracy_meters", sa.Float(), nullable=True),
        sa.Column("location_source", sa.String(length=24), nullable=False, server_default="manual"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("location_source IN ('manual', 'browser_gps')", name="ck_parking_pin_source"),
        sa.CheckConstraint("latitude IS NULL OR (latitude >= -90.0 AND latitude <= 90.0)", name="ck_parking_pin_lat"),
        sa.CheckConstraint("longitude IS NULL OR (longitude >= -180.0 AND longitude <= 180.0)", name="ck_parking_pin_lng"),
        sa.CheckConstraint("gps_accuracy_meters IS NULL OR gps_accuracy_meters >= 0.0", name="ck_parking_pin_acc"),
        sa.ForeignKeyConstraint(["venue_id"], ["venues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parking_location_id"], ["parking_locations.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "venue_id", name="uq_parking_pin_user_venue"),
    )
    op.create_index("ix_parking_pins_venue_id", "parking_pins", ["venue_id"])
    op.create_index("ix_parking_pins_user_id", "parking_pins", ["user_id"])
    op.create_index("ix_parking_pins_user_venue", "parking_pins", ["user_id", "venue_id"])

    op.create_table(
        "outbox_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("venue_id", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("source", sa.String(length=48), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("target_user_id", sa.String(length=64), nullable=True),
        sa.Column("target_vendor_id", sa.String(length=64), nullable=True),
        sa.Column("target_runner_id", sa.String(length=64), nullable=True),
        sa.Column("broadcast_ws", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("invalidate_caches", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(length=240), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'published', 'failed')", name="ck_outbox_status"),
        sa.CheckConstraint("attempts >= 0", name="ck_outbox_attempts_nonneg"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id"),
    )
    op.create_index("ix_outbox_events_event_id", "outbox_events", ["event_id"], unique=True)
    op.create_index("ix_outbox_events_event_type", "outbox_events", ["event_type"])
    op.create_index("ix_outbox_events_venue_id", "outbox_events", ["venue_id"])
    op.create_index("ix_outbox_status_created", "outbox_events", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_outbox_status_created", table_name="outbox_events")
    op.drop_index("ix_outbox_events_venue_id", table_name="outbox_events")
    op.drop_index("ix_outbox_events_event_type", table_name="outbox_events")
    op.drop_index("ix_outbox_events_event_id", table_name="outbox_events")
    op.drop_table("outbox_events")

    op.drop_index("ix_parking_pins_user_venue", table_name="parking_pins")
    op.drop_index("ix_parking_pins_user_id", table_name="parking_pins")
    op.drop_index("ix_parking_pins_venue_id", table_name="parking_pins")
    op.drop_table("parking_pins")

    with op.batch_alter_table("menu_items") as batch_op:
        batch_op.drop_constraint("ck_menu_stock_nonneg", type_="check")
        batch_op.drop_column("stock_quantity")
