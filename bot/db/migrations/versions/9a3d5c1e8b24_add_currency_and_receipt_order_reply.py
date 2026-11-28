from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9a3d5c1e8b24"
down_revision: str | None = "7427085293e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bot_settings",
        sa.Column(
            "eur_rate_toman",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("70000"),
        ),
    )
    op.add_column(
        "bot_settings",
        sa.Column(
            "usd_rate_toman",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("65000"),
        ),
    )
    op.add_column(
        "customers",
        sa.Column(
            "currency",
            sa.String(length=8),
            nullable=False,
            server_default=sa.text("'IRT'"),
        ),
    )
    op.add_column(
        "payment_receipts",
        sa.Column(
            "expected_amount_toman",
            sa.BigInteger(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "payment_receipts",
        sa.Column("order_mode", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "payment_receipts",
        sa.Column("order_package_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "payment_receipts",
        sa.Column("order_config_type_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "payment_receipts",
        sa.Column("order_volume_gb", sa.Float(), nullable=True),
    )
    op.add_column(
        "payment_receipts",
        sa.Column("order_discount_code", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "payment_receipts",
        sa.Column("order_label", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "payment_receipts",
        sa.Column(
            "user_can_reply",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "payment_receipts",
        sa.Column(
            "reply_round",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "payment_receipts",
        sa.Column("reply_prompt_msg_id", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("payment_receipts", "reply_prompt_msg_id")
    op.drop_column("payment_receipts", "reply_round")
    op.drop_column("payment_receipts", "user_can_reply")
    op.drop_column("payment_receipts", "order_label")
    op.drop_column("payment_receipts", "order_discount_code")
    op.drop_column("payment_receipts", "order_volume_gb")
    op.drop_column("payment_receipts", "order_config_type_id")
    op.drop_column("payment_receipts", "order_package_id")
    op.drop_column("payment_receipts", "order_mode")
    op.drop_column("payment_receipts", "expected_amount_toman")
    op.drop_column("customers", "currency")
    op.drop_column("bot_settings", "usd_rate_toman")
    op.drop_column("bot_settings", "eur_rate_toman")
