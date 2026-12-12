"""shuttle_parking_management

Revision ID: f3a9c1b28e40
Revises: d8a731c0e452
Create Date: 2026-12-12 22:58:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "f3a9c1b28e40"
down_revision: Union[str, Sequence[str], None] = "d8a731c0e452"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    # 1. Enhance shuttles table
    with op.batch_alter_table("shuttles") as batch_op:
        batch_op.add_column(sa.Column("pickup_location", sa.String(length=140), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("dropoff_location", sa.String(length=140), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("nearest_gate_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("departure_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("estimated_arrival_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("is_accessible", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(
            sa.Column(
                "accessibility_detail",
                sa.String(length=200),
                nullable=False,
                server_default="Standard coach",
            )
        )
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            )
        )

    if is_pg:
        op.create_index("ix_shuttles_nearest_gate_id", "shuttles", ["nearest_gate_id"], unique=False)
        op.create_check_constraint(
            "ck_shuttle_status",
            "shuttles",
            "status IN ('Available', 'Filling Fast', 'Full', 'Departed', 'Cancelled', 'Unavailable')",
        )
    else:
        op.create_index("ix_shuttles_nearest_gate_id", "shuttles", ["nearest_gate_id"], unique=False)
        with op.batch_alter_table("shuttles") as batch_op:
            batch_op.create_check_constraint(
                "ck_shuttle_status",
                "status IN ('Available', 'Filling Fast', 'Full', 'Departed', 'Cancelled', 'Unavailable')",
            )

    # 2. Enhance shuttle_reservations table
    with op.batch_alter_table("shuttle_reservations") as batch_op:
        batch_op.add_column(sa.Column("reservation_reference", sa.String(length=48), nullable=True))
        batch_op.add_column(sa.Column("idempotency_key", sa.String(length=128), nullable=True))
        batch_op.add_column(
            sa.Column("route_name_snapshot", sa.String(length=140), nullable=False, server_default="")
        )
        batch_op.add_column(
            sa.Column("departure_window_snapshot", sa.String(length=80), nullable=False, server_default="")
        )
        batch_op.add_column(
            sa.Column("requires_accessible", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(sa.Column("notes", sa.String(length=240), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            )
        )

    if is_pg:
        op.create_unique_constraint("uq_shuttle_reservations_ref", "shuttle_reservations", ["reservation_reference"])
        op.create_unique_constraint(
            "uq_shuttle_res_user_idem",
            "shuttle_reservations",
            ["user_id", "idempotency_key"],
        )
        op.create_check_constraint(
            "ck_shuttle_reservation_status",
            "shuttle_reservations",
            "status IN ('Reserved', 'Sample Hold', 'Cancelled')",
        )
    else:
        with op.batch_alter_table("shuttle_reservations") as batch_op:
            batch_op.create_unique_constraint("uq_shuttle_reservations_ref", ["reservation_reference"])
            batch_op.create_unique_constraint("uq_shuttle_res_user_idem", ["user_id", "idempotency_key"])
            batch_op.create_check_constraint(
                "ck_shuttle_reservation_status",
                "status IN ('Reserved', 'Sample Hold', 'Cancelled')",
            )

    # 3. Enhance parking_locations table
    with op.batch_alter_table("parking_locations") as batch_op:
        batch_op.add_column(sa.Column("total_spaces", sa.Integer(), nullable=False, server_default="200"))
        batch_op.add_column(sa.Column("occupied_spaces", sa.Integer(), nullable=False, server_default="100"))
        batch_op.add_column(
            sa.Column("accessible_total_spaces", sa.Integer(), nullable=False, server_default="16")
        )
        batch_op.add_column(
            sa.Column("accessible_occupied_spaces", sa.Integer(), nullable=False, server_default="6")
        )
        batch_op.add_column(sa.Column("nearest_gate_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("distance_meters", sa.Integer(), nullable=False, server_default="250"))
        batch_op.add_column(sa.Column("walking_time_mins", sa.Integer(), nullable=False, server_default="4"))
        batch_op.add_column(
            sa.Column("operating_status", sa.String(length=32), nullable=False, server_default="Open")
        )

    op.create_index("ix_parking_locations_nearest_gate_id", "parking_locations", ["nearest_gate_id"], unique=False)
    if is_pg:
        op.create_check_constraint("ck_parking_total_pos", "parking_locations", "total_spaces > 0")
        op.create_check_constraint(
            "ck_parking_occupied_bounds",
            "parking_locations",
            "occupied_spaces >= 0 AND occupied_spaces <= total_spaces",
        )
        op.create_check_constraint(
            "ck_parking_acc_total_nonneg",
            "parking_locations",
            "accessible_total_spaces >= 0",
        )
        op.create_check_constraint(
            "ck_parking_acc_occupied_bounds",
            "parking_locations",
            "accessible_occupied_spaces >= 0 AND accessible_occupied_spaces <= accessible_total_spaces",
        )
        op.create_check_constraint("ck_parking_dist_nonneg", "parking_locations", "distance_meters >= 0")
        op.create_check_constraint("ck_parking_walk_nonneg", "parking_locations", "walking_time_mins >= 0")
        op.create_check_constraint(
            "ck_parking_operating_status",
            "parking_locations",
            "operating_status IN ('Open', 'Filling Fast', 'Full', 'Closed')",
        )
    else:
        with op.batch_alter_table("parking_locations") as batch_op:
            batch_op.create_check_constraint("ck_parking_total_pos", "total_spaces > 0")
            batch_op.create_check_constraint(
                "ck_parking_occupied_bounds",
                "occupied_spaces >= 0 AND occupied_spaces <= total_spaces",
            )
            batch_op.create_check_constraint("ck_parking_acc_total_nonneg", "accessible_total_spaces >= 0")
            batch_op.create_check_constraint(
                "ck_parking_acc_occupied_bounds",
                "accessible_occupied_spaces >= 0 AND accessible_occupied_spaces <= accessible_total_spaces",
            )
            batch_op.create_check_constraint("ck_parking_dist_nonneg", "distance_meters >= 0")
            batch_op.create_check_constraint("ck_parking_walk_nonneg", "walking_time_mins >= 0")
            batch_op.create_check_constraint(
                "ck_parking_operating_status",
                "operating_status IN ('Open', 'Filling Fast', 'Full', 'Closed')",
            )


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    op.drop_index("ix_parking_locations_nearest_gate_id", table_name="parking_locations")
    if is_pg:
        for ck in (
            "ck_parking_operating_status",
            "ck_parking_walk_nonneg",
            "ck_parking_dist_nonneg",
            "ck_parking_acc_occupied_bounds",
            "ck_parking_acc_total_nonneg",
            "ck_parking_occupied_bounds",
            "ck_parking_total_pos",
        ):
            op.drop_constraint(ck, "parking_locations", type_="check")
    else:
        with op.batch_alter_table("parking_locations") as batch_op:
            for ck in (
                "ck_parking_operating_status",
                "ck_parking_walk_nonneg",
                "ck_parking_dist_nonneg",
                "ck_parking_acc_occupied_bounds",
                "ck_parking_acc_total_nonneg",
                "ck_parking_occupied_bounds",
                "ck_parking_total_pos",
            ):
                batch_op.drop_constraint(ck, type_="check")

    with op.batch_alter_table("parking_locations") as batch_op:
        batch_op.drop_column("operating_status")
        batch_op.drop_column("walking_time_mins")
        batch_op.drop_column("distance_meters")
        batch_op.drop_column("nearest_gate_id")
        batch_op.drop_column("accessible_occupied_spaces")
        batch_op.drop_column("accessible_total_spaces")
        batch_op.drop_column("occupied_spaces")
        batch_op.drop_column("total_spaces")

    if is_pg:
        op.drop_constraint("ck_shuttle_reservation_status", "shuttle_reservations", type_="check")
        op.drop_constraint("uq_shuttle_res_user_idem", "shuttle_reservations", type_="unique")
        op.drop_constraint("uq_shuttle_reservations_ref", "shuttle_reservations", type_="unique")
    else:
        with op.batch_alter_table("shuttle_reservations") as batch_op:
            batch_op.drop_constraint("ck_shuttle_reservation_status", type_="check")
            batch_op.drop_constraint("uq_shuttle_res_user_idem", type_="unique")
            batch_op.drop_constraint("uq_shuttle_reservations_ref", type_="unique")

    with op.batch_alter_table("shuttle_reservations") as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("cancelled_at")
        batch_op.drop_column("notes")
        batch_op.drop_column("requires_accessible")
        batch_op.drop_column("departure_window_snapshot")
        batch_op.drop_column("route_name_snapshot")
        batch_op.drop_column("idempotency_key")
        batch_op.drop_column("reservation_reference")

    op.drop_index("ix_shuttles_nearest_gate_id", table_name="shuttles")
    if is_pg:
        op.drop_constraint("ck_shuttle_status", "shuttles", type_="check")
    else:
        with op.batch_alter_table("shuttles") as batch_op:
            batch_op.drop_constraint("ck_shuttle_status", type_="check")

    with op.batch_alter_table("shuttles") as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("accessibility_detail")
        batch_op.drop_column("is_accessible")
        batch_op.drop_column("estimated_arrival_at")
        batch_op.drop_column("departure_at")
        batch_op.drop_column("nearest_gate_id")
        batch_op.drop_column("dropoff_location")
        batch_op.drop_column("pickup_location")
