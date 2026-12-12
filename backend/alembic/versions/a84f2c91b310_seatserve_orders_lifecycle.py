"""seatserve_orders_lifecycle

Revision ID: a84f2c91b310
Revises: e127b9096646
Create Date: 2026-12-12 12:48:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "a84f2c91b310"
down_revision: Union[str, Sequence[str], None] = "e127b9096646"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_ORDER_STATUS_CHECK = (
    "status IN ('pending', 'accepted', 'preparing', 'ready', 'on_the_way', 'delivered', 'cancelled')"
)
OLD_ORDER_STATUS_CHECK = (
    "status IN ('preparing', 'ready', 'on_the_way', 'delivered', 'cancelled')"
)


def upgrade() -> None:
    # 1. Add venue operating hours columns (IST)
    with op.batch_alter_table("venues") as batch_op:
        batch_op.add_column(
            sa.Column("opens_at_ist", sa.String(length=5), nullable=False, server_default="09:00")
        )
        batch_op.add_column(
            sa.Column("closes_at_ist", sa.String(length=5), nullable=False, server_default="23:30")
        )

    # 2. Add order lifecycle fields to food_orders safely for both PostgreSQL and SQLite
    with op.batch_alter_table("food_orders") as batch_op:
        batch_op.add_column(sa.Column("order_reference", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("idempotency_key", sa.String(length=80), nullable=True))
        batch_op.add_column(sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("preparing_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("out_for_delivery_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))

    op.execute("UPDATE food_orders SET order_reference = id WHERE order_reference IS NULL")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.drop_constraint("ck_order_status", "food_orders", type_="check")
        op.create_check_constraint("ck_order_status", "food_orders", NEW_ORDER_STATUS_CHECK)
        op.alter_column("food_orders", "order_reference", nullable=False)
        op.create_index("ix_food_orders_order_reference", "food_orders", ["order_reference"], unique=True)
        op.create_unique_constraint("uq_orders_user_idempotency", "food_orders", ["user_id", "idempotency_key"])
    else:
        with op.batch_alter_table("food_orders") as batch_op:
            batch_op.alter_column("order_reference", existing_type=sa.String(length=32), nullable=False)
            batch_op.drop_constraint("ck_order_status", type_="check")
            batch_op.create_check_constraint("ck_order_status", NEW_ORDER_STATUS_CHECK)
            batch_op.create_index("ix_food_orders_order_reference", ["order_reference"], unique=True)
            batch_op.create_unique_constraint("uq_orders_user_idempotency", ["user_id", "idempotency_key"])


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.drop_constraint("uq_orders_user_idempotency", "food_orders", type_="unique")
        op.drop_index("ix_food_orders_order_reference", table_name="food_orders")
        op.drop_constraint("ck_order_status", "food_orders", type_="check")
        op.create_check_constraint("ck_order_status", "food_orders", OLD_ORDER_STATUS_CHECK)
    else:
        with op.batch_alter_table("food_orders") as batch_op:
            batch_op.drop_constraint("uq_orders_user_idempotency", type_="unique")
            batch_op.drop_index("ix_food_orders_order_reference")
            batch_op.drop_constraint("ck_order_status", type_="check")
            batch_op.create_check_constraint("ck_order_status", OLD_ORDER_STATUS_CHECK)

    with op.batch_alter_table("food_orders") as batch_op:
        batch_op.drop_column("cancelled_at")
        batch_op.drop_column("delivered_at")
        batch_op.drop_column("out_for_delivery_at")
        batch_op.drop_column("ready_at")
        batch_op.drop_column("preparing_at")
        batch_op.drop_column("accepted_at")
        batch_op.drop_column("idempotency_key")
        batch_op.drop_column("order_reference")

    with op.batch_alter_table("venues") as batch_op:
        batch_op.drop_column("closes_at_ist")
        batch_op.drop_column("opens_at_ist")
