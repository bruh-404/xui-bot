from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4e8a92b1d73"
down_revision: str | None = "9a3d5c1e8b24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "bot_settings",
        sa.Column(
            "active_currency",
            sa.String(length=8),
            nullable=False,
            server_default=sa.text("'IRT'"),
        ),
    )


def downgrade() -> None:
    op.drop_column("bot_settings", "active_currency")
