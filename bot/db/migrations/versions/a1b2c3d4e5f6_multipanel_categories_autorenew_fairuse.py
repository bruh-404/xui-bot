from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | None = "f9c4d21e8a15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "panel_servers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("base_url", sa.String(length=256), nullable=False),
        sa.Column("username", sa.String(length=128), nullable=False),
        sa.Column("password", sa.String(length=256), nullable=False),
        sa.Column("two_factor_code", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("api_token", sa.String(length=256), nullable=False, server_default=""),
        sa.Column("verify_ssl", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("timeout", sa.Float(), nullable=False, server_default=sa.text("15.0")),
        sa.Column("region_code", sa.String(length=8), nullable=False, server_default=""),
        sa.Column("region_flag", sa.String(length=16), nullable=False, server_default=""),
        sa.Column("region_name", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("custom_sub_url", sa.String(length=256), nullable=False, server_default=""),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "store_categories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    for col_name, default_val in [
        ("show_region_enabled", "1"),
        ("extra_traffic_enabled", "1"),
        ("auto_renew_enabled", "1"),
        ("fair_use_auto_reset_enabled", "0"),
        ("expiry_reminders_enabled", "1"),
        ("traffic_alerts_enabled", "1"),
    ]:
        op.add_column(
            "bot_settings",
            sa.Column(col_name, sa.Boolean(), nullable=False, server_default=sa.text(default_val)),
        )

    op.add_column("config_types", sa.Column("panel_id", sa.Integer(), nullable=True))
    op.add_column("config_types", sa.Column("category_id", sa.Integer(), nullable=True))
    op.add_column(
        "config_types",
        sa.Column("allow_extra_traffic", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "config_types",
        sa.Column(
            "extra_traffic_price_per_gb",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )

    op.add_column(
        "packages",
        sa.Column("allow_extra_traffic", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "packages",
        sa.Column(
            "extra_traffic_price_per_gb",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "packages",
        sa.Column(
            "is_fair_use_unlimited", sa.Boolean(), nullable=False, server_default=sa.text("0")
        ),
    )
    op.add_column(
        "packages",
        sa.Column(
            "fair_use_reset_days", sa.Integer(), nullable=False, server_default=sa.text("14")
        ),
    )

    op.add_column("bot_users", sa.Column("panel_id", sa.Integer(), nullable=True))
    op.add_column(
        "bot_users",
        sa.Column("no_expiry", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "bot_users",
        sa.Column("auto_renew_enabled", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "bot_users",
        sa.Column(
            "auto_renew_reserved_toman",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "bot_users",
        sa.Column(
            "is_fair_use_unlimited", sa.Boolean(), nullable=False, server_default=sa.text("0")
        ),
    )
    op.add_column(
        "bot_users",
        sa.Column(
            "fair_use_reset_days", sa.Integer(), nullable=False, server_default=sa.text("14")
        ),
    )
    op.add_column(
        "bot_users",
        sa.Column("fair_use_cycle_started_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "bot_users",
        sa.Column(
            "fair_use_pending_approval", sa.Boolean(), nullable=False, server_default=sa.text("0")
        ),
    )
    op.add_column(
        "bot_users",
        sa.Column("notified_3d", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "bot_users",
        sa.Column("notified_low_10pct", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "bot_users",
        sa.Column("notified_depleted", sa.Boolean(), nullable=False, server_default=sa.text("0")),
    )


def downgrade() -> None:
    for col in [
        "notified_depleted",
        "notified_low_10pct",
        "notified_3d",
        "fair_use_pending_approval",
        "fair_use_cycle_started_at",
        "fair_use_reset_days",
        "is_fair_use_unlimited",
        "auto_renew_reserved_toman",
        "auto_renew_enabled",
        "no_expiry",
        "panel_id",
    ]:
        op.drop_column("bot_users", col)
    for col in [
        "fair_use_reset_days",
        "is_fair_use_unlimited",
        "extra_traffic_price_per_gb",
        "allow_extra_traffic",
    ]:
        op.drop_column("packages", col)
    for col in ["extra_traffic_price_per_gb", "allow_extra_traffic", "category_id", "panel_id"]:
        op.drop_column("config_types", col)
    for col in [
        "traffic_alerts_enabled",
        "expiry_reminders_enabled",
        "fair_use_auto_reset_enabled",
        "auto_renew_enabled",
        "extra_traffic_enabled",
        "show_region_enabled",
    ]:
        op.drop_column("bot_settings", col)
    op.drop_table("store_categories")
    op.drop_table("panel_servers")
