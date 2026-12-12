"""auth_rbac_digital_tickets

Revision ID: d8a731c0e452
Revises: c4e29a8f1d20
Create Date: 2026-12-12 15:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "d8a731c0e452"
down_revision: Union[str, Sequence[str], None] = "c4e29a8f1d20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_USER_ROLE_CHECK = "role IN ('visitor', 'admin', 'vendor', 'runner')"
NEW_USER_ROLE_CHECK = "role IN ('visitor', 'admin', 'vendor', 'runner', 'gate_staff')"
TICKET_ENTRY_STATUS_CHECK = "entry_status IN ('unused', 'used', 'revoked', 'expired')"


def upgrade() -> None:
    bind = op.get_bind()

    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("email", sa.String(length=160), nullable=True))
        batch_op.add_column(sa.Column("password_hash", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("vendor_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("runner_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))

    if bind.dialect.name == "postgresql":
        op.drop_constraint("ck_users_role", "users", type_="check")
        op.create_check_constraint("ck_users_role", "users", NEW_USER_ROLE_CHECK)
        op.create_index("ix_users_email", "users", ["email"], unique=True)
    else:
        with op.batch_alter_table("users") as batch_op:
            batch_op.drop_constraint("ck_users_role", type_="check")
            batch_op.create_check_constraint("ck_users_role", NEW_USER_ROLE_CHECK)
            batch_op.create_index("ix_users_email", ["email"], unique=True)

    op.create_table(
        "refresh_sessions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_refresh_sessions_user_id", "refresh_sessions", ["user_id"], unique=False)
    op.create_index("ix_refresh_sessions_token_hash", "refresh_sessions", ["token_hash"], unique=True)
    op.create_index("ix_refresh_sessions_user_expires", "refresh_sessions", ["user_id", "expires_at"], unique=False)

    with op.batch_alter_table("tickets") as batch_op:
        batch_op.add_column(sa.Column("qr_token", sa.String(length=96), nullable=True))
        batch_op.add_column(sa.Column("requires_accessible", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("entry_status", sa.String(length=24), nullable=False, server_default="unused"))
        batch_op.add_column(sa.Column("validated_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("validated_gate_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("validated_by_user_id", sa.String(length=64), nullable=True))

    if bind.dialect.name == "postgresql":
        op.create_check_constraint("ck_tickets_entry_status", "tickets", TICKET_ENTRY_STATUS_CHECK)
        op.create_index("ix_tickets_qr_token", "tickets", ["qr_token"], unique=True)
    else:
        with op.batch_alter_table("tickets") as batch_op:
            batch_op.create_check_constraint("ck_tickets_entry_status", TICKET_ENTRY_STATUS_CHECK)
            batch_op.create_index("ix_tickets_qr_token", ["qr_token"], unique=True)

    op.create_table(
        "ticket_validation_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("venue_id", sa.String(length=64), nullable=False),
        sa.Column("ticket_id", sa.String(length=64), nullable=True),
        sa.Column("submitted_reference", sa.String(length=128), nullable=False),
        sa.Column("gate_id", sa.String(length=64), nullable=False),
        sa.Column("staff_user_id", sa.String(length=64), nullable=True),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("message", sa.String(length=255), nullable=False),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "outcome IN ('valid', 'already_used', 'wrong_gate', 'invalid_or_expired', 'wrong_venue', 'gate_unavailable')",
            name="ck_ticket_validation_outcome",
        ),
        sa.ForeignKeyConstraint(["venue_id"], ["venues.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ticket_id"], ["tickets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["staff_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ticket_validation_logs_venue_id", "ticket_validation_logs", ["venue_id"], unique=False)
    op.create_index("ix_ticket_validation_logs_ticket_id", "ticket_validation_logs", ["ticket_id"], unique=False)
    op.create_index("ix_ticket_validation_logs_gate_id", "ticket_validation_logs", ["gate_id"], unique=False)
    op.create_index("ix_ticket_validation_venue_time", "ticket_validation_logs", ["venue_id", "validated_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ticket_validation_venue_time", table_name="ticket_validation_logs")
    op.drop_index("ix_ticket_validation_logs_gate_id", table_name="ticket_validation_logs")
    op.drop_index("ix_ticket_validation_logs_ticket_id", table_name="ticket_validation_logs")
    op.drop_index("ix_ticket_validation_logs_venue_id", table_name="ticket_validation_logs")
    op.drop_table("ticket_validation_logs")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.drop_index("ix_tickets_qr_token", table_name="tickets")
        op.drop_constraint("ck_tickets_entry_status", "tickets", type_="check")
    else:
        with op.batch_alter_table("tickets") as batch_op:
            batch_op.drop_index("ix_tickets_qr_token")
            batch_op.drop_constraint("ck_tickets_entry_status", type_="check")

    with op.batch_alter_table("tickets") as batch_op:
        batch_op.drop_column("validated_by_user_id")
        batch_op.drop_column("validated_gate_id")
        batch_op.drop_column("validated_at")
        batch_op.drop_column("entry_status")
        batch_op.drop_column("valid_until")
        batch_op.drop_column("valid_from")
        batch_op.drop_column("requires_accessible")
        batch_op.drop_column("qr_token")

    op.drop_index("ix_refresh_sessions_user_expires", table_name="refresh_sessions")
    op.drop_index("ix_refresh_sessions_token_hash", table_name="refresh_sessions")
    op.drop_index("ix_refresh_sessions_user_id", table_name="refresh_sessions")
    op.drop_table("refresh_sessions")

    if bind.dialect.name == "postgresql":
        op.drop_index("ix_users_email", table_name="users")
        op.drop_constraint("ck_users_role", "users", type_="check")
        op.create_check_constraint("ck_users_role", "users", OLD_USER_ROLE_CHECK)
    else:
        with op.batch_alter_table("users") as batch_op:
            batch_op.drop_index("ix_users_email")
            batch_op.drop_constraint("ck_users_role", type_="check")
            batch_op.create_check_constraint("ck_users_role", OLD_USER_ROLE_CHECK)

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("last_login_at")
        batch_op.drop_column("is_active")
        batch_op.drop_column("runner_id")
        batch_op.drop_column("vendor_id")
        batch_op.drop_column("password_hash")
        batch_op.drop_column("email")
