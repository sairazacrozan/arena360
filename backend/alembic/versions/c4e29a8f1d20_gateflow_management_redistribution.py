"""gateflow_management_redistribution

Revision ID: c4e29a8f1d20
Revises: b91c4e320a71
Create Date: 2026-12-12 14:35:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "c4e29a8f1d20"
down_revision: Union[str, Sequence[str], None] = "b91c4e320a71"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_ALERT_SEVERITY_CHECK = "severity IN ('Normal', 'Rising Queue', 'High Load')"
NEW_ALERT_SEVERITY_CHECK = "severity IN ('Normal', 'Rising Queue', 'High Load', 'Critical')"


def upgrade() -> None:
    bind = op.get_bind()

    with op.batch_alter_table("entrance_gates") as batch_op:
        batch_op.add_column(
            sa.Column("processing_rate_per_counter", sa.Float(), nullable=False, server_default="6.0")
        )
        batch_op.add_column(
            sa.Column("estimated_arrival_rate", sa.Float(), nullable=False, server_default="5.0")
        )
        batch_op.add_column(
            sa.Column("queue_capacity", sa.Integer(), nullable=False, server_default="300")
        )
        batch_op.add_column(
            sa.Column("walk_time_mins", sa.Integer(), nullable=False, server_default="3")
        )
        batch_op.add_column(
            sa.Column("telemetry_source", sa.String(length=48), nullable=False, server_default="simulated_demo")
        )
        batch_op.add_column(
            sa.Column(
                "last_telemetry_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            )
        )

    if bind.dialect.name == "postgresql":
        op.create_check_constraint("ck_gates_counter_rate_nonneg", "entrance_gates", "processing_rate_per_counter >= 0")
        op.create_check_constraint("ck_gates_arrival_rate_nonneg", "entrance_gates", "estimated_arrival_rate >= 0")
        op.create_check_constraint("ck_gates_queue_capacity_pos", "entrance_gates", "queue_capacity >= 1")
        op.create_check_constraint("ck_gates_walk_time_nonneg", "entrance_gates", "walk_time_mins >= 0")
    else:
        with op.batch_alter_table("entrance_gates") as batch_op:
            batch_op.create_check_constraint("ck_gates_counter_rate_nonneg", "processing_rate_per_counter >= 0")
            batch_op.create_check_constraint("ck_gates_arrival_rate_nonneg", "estimated_arrival_rate >= 0")
            batch_op.create_check_constraint("ck_gates_queue_capacity_pos", "queue_capacity >= 1")
            batch_op.create_check_constraint("ck_gates_walk_time_nonneg", "walk_time_mins >= 0")

    with op.batch_alter_table("gate_queue_snapshots") as batch_op:
        batch_op.add_column(
            sa.Column("arrival_rate_per_min", sa.Float(), nullable=False, server_default="0.0")
        )
        batch_op.add_column(
            sa.Column("active_counters", sa.Integer(), nullable=False, server_default="1")
        )
        batch_op.add_column(
            sa.Column("telemetry_source", sa.String(length=48), nullable=False, server_default="simulated_demo")
        )

    if bind.dialect.name == "postgresql":
        op.create_check_constraint("ck_snapshot_arrival_nonneg", "gate_queue_snapshots", "arrival_rate_per_min >= 0")
        op.create_check_constraint("ck_snapshot_counters_nonneg", "gate_queue_snapshots", "active_counters >= 0")
    else:
        with op.batch_alter_table("gate_queue_snapshots") as batch_op:
            batch_op.create_check_constraint("ck_snapshot_arrival_nonneg", "arrival_rate_per_min >= 0")
            batch_op.create_check_constraint("ck_snapshot_counters_nonneg", "active_counters >= 0")

    with op.batch_alter_table("congestion_alerts") as batch_op:
        batch_op.add_column(
            sa.Column("alert_type", sa.String(length=40), nullable=False, server_default="congestion")
        )
        batch_op.add_column(
            sa.Column("dedup_key", sa.String(length=96), nullable=True)
        )
        batch_op.add_column(
            sa.Column("is_acknowledged", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("acknowledged_by", sa.String(length=80), nullable=True)
        )

    if bind.dialect.name == "postgresql":
        op.drop_constraint("ck_alert_severity", "congestion_alerts", type_="check")
        op.create_check_constraint("ck_alert_severity", "congestion_alerts", NEW_ALERT_SEVERITY_CHECK)
        op.create_index("ix_congestion_alerts_dedup_key", "congestion_alerts", ["dedup_key"], unique=False)
    else:
        with op.batch_alter_table("congestion_alerts") as batch_op:
            batch_op.drop_constraint("ck_alert_severity", type_="check")
            batch_op.create_check_constraint("ck_alert_severity", NEW_ALERT_SEVERITY_CHECK)
            batch_op.create_index("ix_congestion_alerts_dedup_key", ["dedup_key"], unique=False)

    op.create_table(
        "gate_redistribution_allocations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("venue_id", sa.String(length=64), nullable=False),
        sa.Column("gate_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=True),
        sa.Column("ticket_id", sa.String(length=64), nullable=True),
        sa.Column("allocated_visitors", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("allocated_visitors >= 1", name="ck_allocation_visitors_pos"),
        sa.ForeignKeyConstraint(["venue_id"], ["venues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["gate_id", "venue_id"],
            ["entrance_gates.id", "entrance_gates.venue_id"],
            ondelete="CASCADE",
            name="fk_allocation_gate_same_venue",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_gate_redistribution_allocations_venue_id", "gate_redistribution_allocations", ["venue_id"], unique=False)
    op.create_index("ix_gate_redistribution_allocations_gate_id", "gate_redistribution_allocations", ["gate_id"], unique=False)
    op.create_index("ix_gate_redistribution_allocations_expires_at", "gate_redistribution_allocations", ["expires_at"], unique=False)
    op.create_index("ix_allocations_gate_expires", "gate_redistribution_allocations", ["gate_id", "expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_allocations_gate_expires", table_name="gate_redistribution_allocations")
    op.drop_index("ix_gate_redistribution_allocations_expires_at", table_name="gate_redistribution_allocations")
    op.drop_index("ix_gate_redistribution_allocations_gate_id", table_name="gate_redistribution_allocations")
    op.drop_index("ix_gate_redistribution_allocations_venue_id", table_name="gate_redistribution_allocations")
    op.drop_table("gate_redistribution_allocations")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.drop_index("ix_congestion_alerts_dedup_key", table_name="congestion_alerts")
        op.drop_constraint("ck_alert_severity", "congestion_alerts", type_="check")
        op.create_check_constraint("ck_alert_severity", "congestion_alerts", OLD_ALERT_SEVERITY_CHECK)
    else:
        with op.batch_alter_table("congestion_alerts") as batch_op:
            batch_op.drop_index("ix_congestion_alerts_dedup_key")
            batch_op.drop_constraint("ck_alert_severity", type_="check")
            batch_op.create_check_constraint("ck_alert_severity", OLD_ALERT_SEVERITY_CHECK)

    with op.batch_alter_table("congestion_alerts") as batch_op:
        batch_op.drop_column("acknowledged_by")
        batch_op.drop_column("acknowledged_at")
        batch_op.drop_column("is_acknowledged")
        batch_op.drop_column("dedup_key")
        batch_op.drop_column("alert_type")

    if bind.dialect.name == "postgresql":
        op.drop_constraint("ck_snapshot_counters_nonneg", "gate_queue_snapshots", type_="check")
        op.drop_constraint("ck_snapshot_arrival_nonneg", "gate_queue_snapshots", type_="check")
    else:
        with op.batch_alter_table("gate_queue_snapshots") as batch_op:
            batch_op.drop_constraint("ck_snapshot_counters_nonneg", type_="check")
            batch_op.drop_constraint("ck_snapshot_arrival_nonneg", type_="check")

    with op.batch_alter_table("gate_queue_snapshots") as batch_op:
        batch_op.drop_column("telemetry_source")
        batch_op.drop_column("active_counters")
        batch_op.drop_column("arrival_rate_per_min")

    if bind.dialect.name == "postgresql":
        op.drop_constraint("ck_gates_walk_time_nonneg", "entrance_gates", type_="check")
        op.drop_constraint("ck_gates_queue_capacity_pos", "entrance_gates", type_="check")
        op.drop_constraint("ck_gates_arrival_rate_nonneg", "entrance_gates", type_="check")
        op.drop_constraint("ck_gates_counter_rate_nonneg", "entrance_gates", type_="check")
    else:
        with op.batch_alter_table("entrance_gates") as batch_op:
            batch_op.drop_constraint("ck_gates_walk_time_nonneg", type_="check")
            batch_op.drop_constraint("ck_gates_queue_capacity_pos", type_="check")
            batch_op.drop_constraint("ck_gates_arrival_rate_nonneg", type_="check")
            batch_op.drop_constraint("ck_gates_counter_rate_nonneg", type_="check")

    with op.batch_alter_table("entrance_gates") as batch_op:
        batch_op.drop_column("last_telemetry_at")
        batch_op.drop_column("telemetry_source")
        batch_op.drop_column("walk_time_mins")
        batch_op.drop_column("queue_capacity")
        batch_op.drop_column("estimated_arrival_rate")
        batch_op.drop_column("processing_rate_per_counter")
