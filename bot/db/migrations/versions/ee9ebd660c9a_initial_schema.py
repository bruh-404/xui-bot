"""initial_schema

Revision ID: ee9ebd660c9a
Revises:
Create Date: 2026-10-28 20:55:06.118029

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "ee9ebd660c9a"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admins",
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=True),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("telegram_id"),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("admin_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target", sa.String(length=128), nullable=True),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_audit_log_admin_id"), ["admin_id"], unique=False)

    op.create_table(
        "billing_periods",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("section", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_by", sa.BigInteger(), nullable=True),
        sa.Column("excel_path", sa.String(length=256), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("billing_periods", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_billing_periods_section"), ["section"], unique=False)

    op.create_table(
        "inbound_map",
        sa.Column("inbound_id", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("inbound_id"),
    )
    op.create_table(
        "billing_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("period_id", sa.Integer(), nullable=False),
        sa.Column("bot_user_id", sa.Integer(), nullable=True),
        sa.Column("user_name", sa.String(length=64), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("billable_bytes", sa.BigInteger(), nullable=False),
        sa.Column("from_value", sa.String(length=64), nullable=True),
        sa.Column("to_value", sa.String(length=64), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("admin_id", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["period_id"],
            ["billing_periods.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("billing_events", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_billing_events_bot_user_id"), ["bot_user_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_billing_events_period_id"), ["period_id"], unique=False
        )

    op.create_table(
        "bot_users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("section", sa.String(length=32), nullable=False),
        sa.Column("sub_id", sa.String(length=64), nullable=False),
        sa.Column("owner_admin_id", sa.BigInteger(), nullable=False),
        sa.Column("total_bytes", sa.BigInteger(), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("expiry_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reset_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("final_used_bytes", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_admin_id"],
            ["admins.telegram_id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("bot_users", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_bot_users_expiry_at"), ["expiry_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_bot_users_name"), ["name"], unique=True)
        batch_op.create_index(batch_op.f("ix_bot_users_sub_id"), ["sub_id"], unique=True)

    op.create_table(
        "user_clients",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bot_user_id", sa.Integer(), nullable=False),
        sa.Column("inbound_id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=128), nullable=False),
        sa.Column("client_uuid", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["bot_user_id"], ["bot_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("user_clients", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_user_clients_bot_user_id"), ["bot_user_id"], unique=False
        )
        batch_op.create_index(batch_op.f("ix_user_clients_email"), ["email"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("user_clients", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_user_clients_email"))
        batch_op.drop_index(batch_op.f("ix_user_clients_bot_user_id"))

    op.drop_table("user_clients")
    with op.batch_alter_table("bot_users", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_bot_users_sub_id"))
        batch_op.drop_index(batch_op.f("ix_bot_users_name"))
        batch_op.drop_index(batch_op.f("ix_bot_users_expiry_at"))

    op.drop_table("bot_users")
    with op.batch_alter_table("billing_events", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_billing_events_period_id"))
        batch_op.drop_index(batch_op.f("ix_billing_events_bot_user_id"))

    op.drop_table("billing_events")
    op.drop_table("inbound_map")
    with op.batch_alter_table("billing_periods", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_billing_periods_section"))

    op.drop_table("billing_periods")
    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_audit_log_admin_id"))

    op.drop_table("audit_log")
    op.drop_table("admins")
