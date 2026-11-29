from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e8b3c14a9f02"
down_revision: str | None = "d7f2a18c4e90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "payment_receipts",
        sa.Column("channel_message_text", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("payment_receipts", "channel_message_text")
