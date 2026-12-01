from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f9c4d21e8a15"
down_revision: str | None = "e8b3c14a9f02"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "reward_campaigns",
        sa.Column("max_total_claims", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "reward_campaigns",
        sa.Column("total_claims_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "reward_campaigns",
        sa.Column("max_claims_per_user", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )
    op.add_column(
        "campaign_progress",
        sa.Column("unlocked_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("campaign_progress", "unlocked_at")
    op.drop_column("reward_campaigns", "max_claims_per_user")
    op.drop_column("reward_campaigns", "total_claims_count")
    op.drop_column("reward_campaigns", "max_total_claims")
