"""add_store_wallet_referral_test_finance

Revision ID: 4c40be4e690c
Revises: ee9ebd660c9a
Create Date: 2026-11-28 14:50:06.273924

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "4c40be4e690c"
down_revision: Union[str, None] = "ee9ebd660c9a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bot_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("card_number", sa.String(length=64), nullable=True),
        sa.Column("card_holder_name", sa.String(length=128), nullable=True),
        sa.Column("receipt_channel_id", sa.BigInteger(), nullable=True),
        sa.Column("support_contacts", sa.Text(), nullable=False),
        sa.Column("welcome_message", sa.Text(), nullable=True),
        sa.Column("test_scope", sa.String(length=32), nullable=False),
        sa.Column("test_cooldown_days", sa.Integer(), nullable=False),
        sa.Column("referral_enabled", sa.Boolean(), nullable=False),
        sa.Column("referral_mode", sa.String(length=32), nullable=False),
        sa.Column("referral_threshold", sa.Integer(), nullable=False),
        sa.Column("referral_reward_type", sa.String(length=16), nullable=False),
        sa.Column("referral_reward_value", sa.Integer(), nullable=False),
        sa.Column("referral_lock_until_used", sa.Boolean(), nullable=False),
        sa.Column("first_purchase_discount_enabled", sa.Boolean(), nullable=False),
        sa.Column("first_purchase_discount_type", sa.String(length=16), nullable=False),
        sa.Column("first_purchase_discount_value", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "config_types",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("allow_custom_gb", sa.Boolean(), nullable=False),
        sa.Column("price_per_gb", sa.BigInteger(), nullable=False),
        sa.Column("custom_gb_default_days", sa.Integer(), nullable=False),
        sa.Column("custom_gb_min", sa.Float(), nullable=False),
        sa.Column("custom_gb_max", sa.Float(), nullable=False),
        sa.Column("custom_gb_limit_ip", sa.Integer(), nullable=False),
        sa.Column("cost_per_gb", sa.BigInteger(), nullable=False),
        sa.Column("auto_delete_days", sa.Integer(), nullable=False),
        sa.Column("test_enabled", sa.Boolean(), nullable=False),
        sa.Column("test_volume_gb", sa.Float(), nullable=False),
        sa.Column("test_duration_hours", sa.Integer(), nullable=False),
        sa.Column("test_limit_ip", sa.Integer(), nullable=False),
        sa.Column("test_cleanup_days", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    with op.batch_alter_table("config_types", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_config_types_slug"), ["slug"], unique=True)

    op.create_table(
        "customers",
        sa.Column("telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("full_name", sa.String(length=128), nullable=False),
        sa.Column("wallet_balance", sa.BigInteger(), nullable=False),
        sa.Column("referral_code", sa.String(length=32), nullable=False),
        sa.Column("referred_by_id", sa.BigInteger(), nullable=True),
        sa.Column("has_purchased", sa.Boolean(), nullable=False),
        sa.Column("referral_progress_count", sa.Integer(), nullable=False),
        sa.Column("active_referral_discount_id", sa.Integer(), nullable=True),
        sa.Column("is_blocked", sa.Boolean(), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["referred_by_id"], ["customers.telegram_id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("telegram_id"),
    )
    with op.batch_alter_table("customers", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_customers_referral_code"), ["referral_code"], unique=True
        )
        batch_op.create_index(batch_op.f("ix_customers_username"), ["username"], unique=False)

    op.create_table(
        "iran_servers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("monthly_price_toman", sa.BigInteger(), nullable=False),
        sa.Column("purchase_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_renewal_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_reminded_for_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("iran_servers", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_iran_servers_next_renewal_date"), ["next_renewal_date"], unique=False
        )

    op.create_table(
        "config_type_inbounds",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("config_type_id", sa.Integer(), nullable=False),
        sa.Column("inbound_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["config_type_id"], ["config_types.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("config_type_id", "inbound_id", name="uq_ct_inbound"),
    )
    with op.batch_alter_table("config_type_inbounds", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_config_type_inbounds_config_type_id"), ["config_type_id"], unique=False
        )

    op.create_table(
        "config_type_test_inbounds",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("config_type_id", sa.Integer(), nullable=False),
        sa.Column("inbound_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["config_type_id"], ["config_types.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("config_type_id", "inbound_id", name="uq_ct_test_inbound"),
    )
    with op.batch_alter_table("config_type_test_inbounds", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_config_type_test_inbounds_config_type_id"),
            ["config_type_id"],
            unique=False,
        )

    op.create_table(
        "discount_codes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("discount_type", sa.String(length=16), nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.Column("max_discount_toman", sa.BigInteger(), nullable=True),
        sa.Column("min_purchase_toman", sa.BigInteger(), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_uses", sa.Integer(), nullable=False),
        sa.Column("used_count", sa.Integer(), nullable=False),
        sa.Column("owner_tg_id", sa.BigInteger(), nullable=True),
        sa.Column("is_first_purchase_only", sa.Boolean(), nullable=False),
        sa.Column("is_referral_reward", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("discount_codes", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_discount_codes_code"), ["code"], unique=True)
        batch_op.create_index(
            batch_op.f("ix_discount_codes_owner_tg_id"), ["owner_tg_id"], unique=False
        )

    op.create_table(
        "packages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("config_type_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("volume_gb", sa.Float(), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("limit_ip", sa.Integer(), nullable=False),
        sa.Column("limit_hwid", sa.Integer(), nullable=False),
        sa.Column("price_toman", sa.BigInteger(), nullable=False),
        sa.Column("inbound_ids_override", sa.String(length=256), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["config_type_id"], ["config_types.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("packages", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_packages_config_type_id"), ["config_type_id"], unique=False
        )

    op.create_table(
        "payment_receipts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("customer_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("amount_toman", sa.BigInteger(), nullable=False),
        sa.Column("receipt_type", sa.String(length=16), nullable=False),
        sa.Column("receipt_file_id", sa.String(length=256), nullable=True),
        sa.Column("receipt_text", sa.Text(), nullable=True),
        sa.Column("channel_id", sa.BigInteger(), nullable=True),
        sa.Column("channel_message_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("payment_receipts", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_payment_receipts_customer_tg_id"), ["customer_tg_id"], unique=False
        )
        batch_op.create_index(batch_op.f("ix_payment_receipts_status"), ["status"], unique=False)

    op.create_table(
        "discount_usages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("discount_code_id", sa.Integer(), nullable=False),
        sa.Column("customer_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("discount_amount_toman", sa.BigInteger(), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["discount_code_id"], ["discount_codes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("discount_usages", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_discount_usages_customer_tg_id"), ["customer_tg_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_discount_usages_discount_code_id"), ["discount_code_id"], unique=False
        )

    op.create_table(
        "test_claims",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("customer_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("config_type_id", sa.Integer(), nullable=False),
        sa.Column("bot_user_id", sa.Integer(), nullable=True),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["bot_user_id"], ["bot_users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["config_type_id"], ["config_types.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("test_claims", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_test_claims_claimed_at"), ["claimed_at"], unique=False)
        batch_op.create_index(
            batch_op.f("ix_test_claims_config_type_id"), ["config_type_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_test_claims_customer_tg_id"), ["customer_tg_id"], unique=False
        )

    op.create_table(
        "wallet_transactions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("customer_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("tx_type", sa.String(length=32), nullable=False),
        sa.Column("amount_toman", sa.BigInteger(), nullable=False),
        sa.Column("gross_amount_toman", sa.BigInteger(), nullable=False),
        sa.Column("discount_toman", sa.BigInteger(), nullable=False),
        sa.Column("discount_code_id", sa.Integer(), nullable=True),
        sa.Column("receipt_id", sa.Integer(), nullable=True),
        sa.Column("bot_user_id", sa.Integer(), nullable=True),
        sa.Column("config_type_id", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["bot_user_id"], ["bot_users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["customer_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["discount_code_id"], ["discount_codes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["receipt_id"], ["payment_receipts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("wallet_transactions", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_wallet_transactions_created_at"), ["created_at"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_wallet_transactions_customer_tg_id"), ["customer_tg_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_wallet_transactions_tx_type"), ["tx_type"], unique=False
        )

    with op.batch_alter_table("billing_periods", schema=None) as batch_op:
        batch_op.alter_column(
            "section",
            existing_type=sa.VARCHAR(length=32),
            type_=sa.String(length=64),
            existing_nullable=False,
        )

    with op.batch_alter_table("bot_users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("config_type_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("package_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("customer_tg_id", sa.BigInteger(), nullable=True))
        batch_op.add_column(
            sa.Column("is_test", sa.Boolean(), server_default=sa.text("0"), nullable=False)
        )
        batch_op.add_column(
            sa.Column("limit_ip", sa.Integer(), server_default=sa.text("0"), nullable=False)
        )
        batch_op.add_column(
            sa.Column("limit_hwid", sa.Integer(), server_default=sa.text("0"), nullable=False)
        )
        batch_op.add_column(
            sa.Column("expired_or_depleted_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "low_time_notified", sa.Boolean(), server_default=sa.text("0"), nullable=False
            )
        )
        batch_op.add_column(
            sa.Column("low_vol_notified", sa.Boolean(), server_default=sa.text("0"), nullable=False)
        )
        batch_op.add_column(
            sa.Column(
                "last_known_used_bytes",
                sa.BigInteger(),
                server_default=sa.text("0"),
                nullable=False,
            )
        )
        batch_op.alter_column(
            "section",
            existing_type=sa.VARCHAR(length=32),
            type_=sa.String(length=64),
            existing_nullable=False,
        )
        batch_op.alter_column("owner_admin_id", existing_type=sa.BIGINT(), nullable=True)
        batch_op.create_index(
            batch_op.f("ix_bot_users_config_type_id"), ["config_type_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_bot_users_customer_tg_id"), ["customer_tg_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_bot_users_expired_or_depleted_at"),
            ["expired_or_depleted_at"],
            unique=False,
        )
        batch_op.create_index(batch_op.f("ix_bot_users_is_test"), ["is_test"], unique=False)
        batch_op.create_index(batch_op.f("ix_bot_users_section"), ["section"], unique=False)
        batch_op.create_foreign_key(
            "fk_bot_users_config_type_id",
            "config_types",
            ["config_type_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_bot_users_package_id", "packages", ["package_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_foreign_key(
            "fk_bot_users_customer_tg_id",
            "customers",
            ["customer_tg_id"],
            ["telegram_id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("bot_users", schema=None) as batch_op:
        batch_op.drop_constraint("fk_bot_users_customer_tg_id", type_="foreignkey")
        batch_op.drop_constraint("fk_bot_users_package_id", type_="foreignkey")
        batch_op.drop_constraint("fk_bot_users_config_type_id", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_bot_users_section"))
        batch_op.drop_index(batch_op.f("ix_bot_users_is_test"))
        batch_op.drop_index(batch_op.f("ix_bot_users_expired_or_depleted_at"))
        batch_op.drop_index(batch_op.f("ix_bot_users_customer_tg_id"))
        batch_op.drop_index(batch_op.f("ix_bot_users_config_type_id"))
        batch_op.alter_column("owner_admin_id", existing_type=sa.BIGINT(), nullable=False)
        batch_op.alter_column(
            "section",
            existing_type=sa.String(length=64),
            type_=sa.VARCHAR(length=32),
            existing_nullable=False,
        )
        batch_op.drop_column("last_known_used_bytes")
        batch_op.drop_column("low_vol_notified")
        batch_op.drop_column("low_time_notified")
        batch_op.drop_column("expired_or_depleted_at")
        batch_op.drop_column("limit_hwid")
        batch_op.drop_column("limit_ip")
        batch_op.drop_column("is_test")
        batch_op.drop_column("customer_tg_id")
        batch_op.drop_column("package_id")
        batch_op.drop_column("config_type_id")

    with op.batch_alter_table("billing_periods", schema=None) as batch_op:
        batch_op.alter_column(
            "section",
            existing_type=sa.String(length=64),
            type_=sa.VARCHAR(length=32),
            existing_nullable=False,
        )

    with op.batch_alter_table("wallet_transactions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_wallet_transactions_tx_type"))
        batch_op.drop_index(batch_op.f("ix_wallet_transactions_customer_tg_id"))
        batch_op.drop_index(batch_op.f("ix_wallet_transactions_created_at"))

    op.drop_table("wallet_transactions")
    with op.batch_alter_table("test_claims", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_test_claims_customer_tg_id"))
        batch_op.drop_index(batch_op.f("ix_test_claims_config_type_id"))
        batch_op.drop_index(batch_op.f("ix_test_claims_claimed_at"))

    op.drop_table("test_claims")
    with op.batch_alter_table("discount_usages", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_discount_usages_discount_code_id"))
        batch_op.drop_index(batch_op.f("ix_discount_usages_customer_tg_id"))

    op.drop_table("discount_usages")
    with op.batch_alter_table("payment_receipts", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_payment_receipts_status"))
        batch_op.drop_index(batch_op.f("ix_payment_receipts_customer_tg_id"))

    op.drop_table("payment_receipts")
    with op.batch_alter_table("packages", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_packages_config_type_id"))

    op.drop_table("packages")
    with op.batch_alter_table("discount_codes", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_discount_codes_owner_tg_id"))
        batch_op.drop_index(batch_op.f("ix_discount_codes_code"))

    op.drop_table("discount_codes")
    with op.batch_alter_table("config_type_test_inbounds", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_config_type_test_inbounds_config_type_id"))

    op.drop_table("config_type_test_inbounds")
    with op.batch_alter_table("config_type_inbounds", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_config_type_inbounds_config_type_id"))

    op.drop_table("config_type_inbounds")
    with op.batch_alter_table("iran_servers", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_iran_servers_next_renewal_date"))

    op.drop_table("iran_servers")
    with op.batch_alter_table("customers", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_customers_username"))
        batch_op.drop_index(batch_op.f("ix_customers_referral_code"))

    op.drop_table("customers")
    with op.batch_alter_table("config_types", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_config_types_slug"))

    op.drop_table("config_types")
    op.drop_table("bot_settings")
