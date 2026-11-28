from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d7f2a18c4e90"
down_revision: str | None = "c4e8a92b1d73"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bot_users",
        sa.Column(
            "notified_2d",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "bot_users",
        sa.Column(
            "notified_1h",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "payment_receipts",
        sa.Column("order_bot_user_id", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("payment_receipts", "order_bot_user_id")
    op.drop_column("bot_users", "notified_1h")
    op.drop_column("bot_users", "notified_2d")
