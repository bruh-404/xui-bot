from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: str | Sequence[str] | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("bot_settings") as batch_op:
        batch_op.add_column(
            sa.Column(
                "force_join_scope",
                sa.String(length=16),
                nullable=False,
                server_default="all",
            )
        )
        batch_op.add_column(
            sa.Column("link_reset_enabled", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(
            sa.Column(
                "link_reset_cooldown_minutes",
                sa.Integer(),
                nullable=False,
                server_default="60",
            )
        )
        batch_op.add_column(
            sa.Column("gifts_enabled", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(
            sa.Column("gift_direct_enabled", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(
            sa.Column("gift_code_enabled", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(
            sa.Column("gift_code_ttl_hours", sa.Integer(), nullable=False, server_default="48")
        )
        batch_op.add_column(
            sa.Column("backup_enabled", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("backup_source", sa.String(length=16), nullable=False, server_default="both")
        )
        batch_op.add_column(
            sa.Column(
                "backup_interval_unit", sa.String(length=16), nullable=False, server_default="days"
            )
        )
        batch_op.add_column(
            sa.Column("backup_interval_value", sa.Integer(), nullable=False, server_default="1")
        )
        batch_op.add_column(
            sa.Column("backup_retention_periods", sa.Integer(), nullable=False, server_default="4")
        )
        batch_op.add_column(sa.Column("backup_chat_id", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("backup_thread_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("backup_last_run_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("receipt_thread_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("tutorials_chat_id", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("tutorials_thread_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("app_files_chat_id", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("app_files_thread_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("support_forum_chat_id", sa.BigInteger(), nullable=True))
        batch_op.add_column(sa.Column("support_directory_msg_ids", sa.Text(), nullable=True))

    with op.batch_alter_table("customers") as batch_op:
        batch_op.add_column(sa.Column("support_topic_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("support_pin_msg_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_customers_support_topic_id", ["support_topic_id"], unique=False)

    with op.batch_alter_table("bot_users") as batch_op:
        batch_op.add_column(
            sa.Column("last_link_reset_at", sa.DateTime(timezone=True), nullable=True)
        )

    op.create_table(
        "gift_vouchers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("sender_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("gift_type", sa.String(length=16), nullable=False),
        sa.Column("delivery_mode", sa.String(length=16), nullable=False),
        sa.Column("amount_toman", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("package_id", sa.Integer(), nullable=True),
        sa.Column("config_type_id", sa.Integer(), nullable=True),
        sa.Column("recipient_tg_id", sa.BigInteger(), nullable=True),
        sa.Column("recipient_username", sa.String(length=64), nullable=True),
        sa.Column("message_text", sa.Text(), nullable=True),
        sa.Column("code", sa.String(length=64), nullable=True),
        sa.Column("code_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("regen_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
        sa.Column("redeemed_by_tg_id", sa.BigInteger(), nullable=True),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_bot_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["sender_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["package_id"], ["packages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["config_type_id"], ["config_types.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_gift_vouchers_sender_tg_id", "gift_vouchers", ["sender_tg_id"])
    op.create_index("ix_gift_vouchers_recipient_tg_id", "gift_vouchers", ["recipient_tg_id"])
    op.create_index("ix_gift_vouchers_recipient_username", "gift_vouchers", ["recipient_username"])
    op.create_index("ix_gift_vouchers_code", "gift_vouchers", ["code"], unique=True)
    op.create_index("ix_gift_vouchers_status", "gift_vouchers", ["status"])

    op.create_table(
        "backup_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("period_key", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=False),
        sa.Column("panel_id", sa.Integer(), nullable=True),
        sa.Column("panel_name", sa.String(length=64), nullable=True),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("thread_id", sa.Integer(), nullable=True),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_backup_records_period_key", "backup_records", ["period_key"])
    op.create_index("ix_backup_records_chat_id", "backup_records", ["chat_id"])
    op.create_index("ix_backup_records_created_at", "backup_records", ["created_at"])

    op.create_table(
        "support_tickets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("customer_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("subject", sa.String(length=160), nullable=True),
        sa.Column("last_message_preview", sa.Text(), nullable=True),
        sa.Column("forum_chat_id", sa.BigInteger(), nullable=True),
        sa.Column("topic_thread_id", sa.Integer(), nullable=True),
        sa.Column("general_queue_msg_id", sa.Integer(), nullable=True),
        sa.Column("last_customer_msg_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_admin_reply_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["customer_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_support_tickets_customer_tg_id", "support_tickets", ["customer_tg_id"])
    op.create_index("ix_support_tickets_status", "support_tickets", ["status"])
    op.create_index(
        "ix_support_tickets_general_queue_msg_id", "support_tickets", ["general_queue_msg_id"]
    )

    op.create_table(
        "support_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ticket_id", sa.Integer(), nullable=False),
        sa.Column("sender_role", sa.String(length=16), nullable=False),
        sa.Column("sender_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("content_text", sa.Text(), nullable=True),
        sa.Column("media_type", sa.String(length=24), nullable=True),
        sa.Column("media_file_id", sa.String(length=256), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ticket_id"], ["support_tickets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_support_messages_ticket_id", "support_messages", ["ticket_id"])


def downgrade() -> None:
    op.drop_index("ix_support_messages_ticket_id", table_name="support_messages")
    op.drop_table("support_messages")
    op.drop_index("ix_support_tickets_general_queue_msg_id", table_name="support_tickets")
    op.drop_index("ix_support_tickets_status", table_name="support_tickets")
    op.drop_index("ix_support_tickets_customer_tg_id", table_name="support_tickets")
    op.drop_table("support_tickets")
    op.drop_index("ix_backup_records_created_at", table_name="backup_records")
    op.drop_index("ix_backup_records_chat_id", table_name="backup_records")
    op.drop_index("ix_backup_records_period_key", table_name="backup_records")
    op.drop_table("backup_records")
    op.drop_index("ix_gift_vouchers_status", table_name="gift_vouchers")
    op.drop_index("ix_gift_vouchers_code", table_name="gift_vouchers")
    op.drop_index("ix_gift_vouchers_recipient_username", table_name="gift_vouchers")
    op.drop_index("ix_gift_vouchers_recipient_tg_id", table_name="gift_vouchers")
    op.drop_index("ix_gift_vouchers_sender_tg_id", table_name="gift_vouchers")
    op.drop_table("gift_vouchers")

    with op.batch_alter_table("bot_users") as batch_op:
        batch_op.drop_column("last_link_reset_at")

    with op.batch_alter_table("customers") as batch_op:
        batch_op.drop_index("ix_customers_support_topic_id")
        batch_op.drop_column("support_pin_msg_id")
        batch_op.drop_column("support_topic_id")

    with op.batch_alter_table("bot_settings") as batch_op:
        for col in (
            "support_directory_msg_ids",
            "support_forum_chat_id",
            "app_files_thread_id",
            "app_files_chat_id",
            "tutorials_thread_id",
            "tutorials_chat_id",
            "receipt_thread_id",
            "backup_last_run_at",
            "backup_thread_id",
            "backup_chat_id",
            "backup_retention_periods",
            "backup_interval_value",
            "backup_interval_unit",
            "backup_source",
            "backup_enabled",
            "gift_code_ttl_hours",
            "gift_code_enabled",
            "gift_direct_enabled",
            "gifts_enabled",
            "link_reset_cooldown_minutes",
            "link_reset_enabled",
            "force_join_scope",
        ):
            batch_op.drop_column(col)
