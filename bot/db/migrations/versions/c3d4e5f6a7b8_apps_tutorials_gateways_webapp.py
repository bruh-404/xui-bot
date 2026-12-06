from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: str | Sequence[str] | None = "b2c3d4e5f6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("bot_settings") as batch_op:
        batch_op.add_column(
            sa.Column(
                "apps_auto_update_enabled", sa.Boolean(), nullable=False, server_default=sa.true()
            )
        )
        batch_op.add_column(
            sa.Column("apps_auto_update_hours", sa.Integer(), nullable=False, server_default="24")
        )
        batch_op.add_column(
            sa.Column("apps_last_checked_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("webapp_public_url", sa.String(length=256), nullable=True))
        batch_op.add_column(
            sa.Column("gw_stars_enabled", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("gw_stars_rate_toman", sa.BigInteger(), nullable=False, server_default="1500")
        )
        batch_op.add_column(
            sa.Column("gw_oxapay_enabled", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("gw_oxapay_merchant_key", sa.String(length=256), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "gw_nowpayments_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )
        batch_op.add_column(
            sa.Column("gw_nowpayments_api_key", sa.String(length=256), nullable=True)
        )
        batch_op.add_column(
            sa.Column("gw_nowpayments_ipn_secret", sa.String(length=256), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "gw_crypto_direct_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )
        batch_op.add_column(sa.Column("gw_ton_wallet", sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column("gw_usdt_trc20_wallet", sa.String(length=128), nullable=True))
        batch_op.add_column(
            sa.Column("gw_ton_rate_toman", sa.BigInteger(), nullable=False, server_default="250000")
        )
        batch_op.add_column(
            sa.Column("gw_zibal_enabled", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(sa.Column("gw_zibal_merchant", sa.String(length=128), nullable=True))
        batch_op.add_column(
            sa.Column(
                "gw_zarinpal_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )
        batch_op.add_column(sa.Column("gw_zarinpal_merchant", sa.String(length=128), nullable=True))
        batch_op.add_column(
            sa.Column(
                "gw_sms_card_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )
        batch_op.add_column(sa.Column("gw_sms_secret", sa.String(length=128), nullable=True))

    op.create_table(
        "client_apps",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("platform", sa.String(length=16), nullable=False),
        sa.Column("deep_link_template", sa.String(length=256), nullable=True),
        sa.Column("source_type", sa.String(length=16), nullable=False, server_default="direct"),
        sa.Column("github_repo", sa.String(length=128), nullable=True),
        sa.Column("asset_keyword", sa.String(length=128), nullable=True),
        sa.Column("download_url", sa.String(length=512), nullable=False),
        sa.Column("store_fallback_url", sa.String(length=512), nullable=True),
        sa.Column("latest_version", sa.String(length=64), nullable=True),
        sa.Column("last_status_ok", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("telegram_file_id", sa.String(length=256), nullable=True),
        sa.Column("telegram_file_name", sa.String(length=128), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_client_apps_slug", "client_apps", ["slug"], unique=True)
    op.create_index("ix_client_apps_platform", "client_apps", ["platform"])

    op.create_table(
        "tutorial_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("platform", sa.String(length=16), nullable=False),
        sa.Column("app_slug", sa.String(length=64), nullable=True),
        sa.Column("title_fa", sa.String(length=128), nullable=False),
        sa.Column("title_en", sa.String(length=128), nullable=False),
        sa.Column("title_de", sa.String(length=128), nullable=False),
        sa.Column("body_fa", sa.Text(), nullable=False),
        sa.Column("body_en", sa.Text(), nullable=False),
        sa.Column("body_de", sa.Text(), nullable=False),
        sa.Column("media_type", sa.String(length=24), nullable=True),
        sa.Column("media_file_id", sa.String(length=256), nullable=True),
        sa.Column("local_media_path", sa.String(length=256), nullable=True),
        sa.Column("source_chat_id", sa.BigInteger(), nullable=True),
        sa.Column("source_message_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_tutorial_items_slug", "tutorial_items", ["slug"], unique=True)
    op.create_index("ix_tutorial_items_platform", "tutorial_items", ["platform"])

    op.create_table(
        "payment_invoices",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("invoice_ref", sa.String(length=64), nullable=False),
        sa.Column("customer_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("gateway", sa.String(length=24), nullable=False),
        sa.Column("amount_toman", sa.BigInteger(), nullable=False),
        sa.Column("payable_amount_toman", sa.BigInteger(), nullable=False),
        sa.Column("external_id", sa.String(length=128), nullable=True),
        sa.Column("pay_url", sa.String(length=512), nullable=True),
        sa.Column("crypto_currency", sa.String(length=16), nullable=True),
        sa.Column("crypto_amount", sa.String(length=64), nullable=True),
        sa.Column("memo_tag", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("invoice_ref"),
    )
    op.create_index(
        "ix_payment_invoices_invoice_ref", "payment_invoices", ["invoice_ref"], unique=True
    )
    op.create_index("ix_payment_invoices_customer_tg_id", "payment_invoices", ["customer_tg_id"])
    op.create_index("ix_payment_invoices_gateway", "payment_invoices", ["gateway"])
    op.create_index("ix_payment_invoices_external_id", "payment_invoices", ["external_id"])
    op.create_index("ix_payment_invoices_memo_tag", "payment_invoices", ["memo_tag"])
    op.create_index("ix_payment_invoices_status", "payment_invoices", ["status"])


def downgrade() -> None:
    op.drop_index("ix_payment_invoices_status", table_name="payment_invoices")
    op.drop_index("ix_payment_invoices_memo_tag", table_name="payment_invoices")
    op.drop_index("ix_payment_invoices_external_id", table_name="payment_invoices")
    op.drop_index("ix_payment_invoices_gateway", table_name="payment_invoices")
    op.drop_index("ix_payment_invoices_customer_tg_id", table_name="payment_invoices")
    op.drop_index("ix_payment_invoices_invoice_ref", table_name="payment_invoices")
    op.drop_table("payment_invoices")
    op.drop_index("ix_tutorial_items_platform", table_name="tutorial_items")
    op.drop_index("ix_tutorial_items_slug", table_name="tutorial_items")
    op.drop_table("tutorial_items")
    op.drop_index("ix_client_apps_platform", table_name="client_apps")
    op.drop_index("ix_client_apps_slug", table_name="client_apps")
    op.drop_table("client_apps")

    with op.batch_alter_table("bot_settings") as batch_op:
        for col in (
            "gw_sms_secret",
            "gw_sms_card_enabled",
            "gw_zarinpal_merchant",
            "gw_zarinpal_enabled",
            "gw_zibal_merchant",
            "gw_zibal_enabled",
            "gw_ton_rate_toman",
            "gw_usdt_trc20_wallet",
            "gw_ton_wallet",
            "gw_crypto_direct_enabled",
            "gw_nowpayments_ipn_secret",
            "gw_nowpayments_api_key",
            "gw_nowpayments_enabled",
            "gw_oxapay_merchant_key",
            "gw_oxapay_enabled",
            "gw_stars_rate_toman",
            "gw_stars_enabled",
            "webapp_public_url",
            "apps_last_checked_at",
            "apps_auto_update_hours",
            "apps_auto_update_enabled",
        ):
            batch_op.drop_column(col)
