"""multivendor_checkout_reference

Revision ID: b91c4e320a71
Revises: a84f2c91b310
Create Date: 2026-12-12 13:10:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "b91c4e320a71"
down_revision: Union[str, Sequence[str], None] = "a84f2c91b310"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("food_orders") as batch_op:
        batch_op.add_column(sa.Column("checkout_reference", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("checkout_idempotency_key", sa.String(length=80), nullable=True))

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.create_index("ix_food_orders_checkout_reference", "food_orders", ["checkout_reference"], unique=False)
        op.create_index(
            "ix_food_orders_checkout_idempotency_key",
            "food_orders",
            ["checkout_idempotency_key"],
            unique=False,
        )
        op.create_unique_constraint(
            "uq_orders_user_vendor_checkout_idem",
            "food_orders",
            ["user_id", "vendor_id", "checkout_idempotency_key"],
        )
    else:
        with op.batch_alter_table("food_orders") as batch_op:
            batch_op.create_index("ix_food_orders_checkout_reference", ["checkout_reference"], unique=False)
            batch_op.create_index(
                "ix_food_orders_checkout_idempotency_key",
                ["checkout_idempotency_key"],
                unique=False,
            )
            batch_op.create_unique_constraint(
                "uq_orders_user_vendor_checkout_idem",
                ["user_id", "vendor_id", "checkout_idempotency_key"],
            )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.drop_constraint("uq_orders_user_vendor_checkout_idem", "food_orders", type_="unique")
        op.drop_index("ix_food_orders_checkout_idempotency_key", table_name="food_orders")
        op.drop_index("ix_food_orders_checkout_reference", table_name="food_orders")
    else:
        with op.batch_alter_table("food_orders") as batch_op:
            batch_op.drop_constraint("uq_orders_user_vendor_checkout_idem", type_="unique")
            batch_op.drop_index("ix_food_orders_checkout_idempotency_key")
            batch_op.drop_index("ix_food_orders_checkout_reference")

    with op.batch_alter_table("food_orders") as batch_op:
        batch_op.drop_column("checkout_idempotency_key")
        batch_op.drop_column("checkout_reference")
