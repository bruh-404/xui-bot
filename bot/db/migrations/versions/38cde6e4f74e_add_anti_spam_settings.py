from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "38cde6e4f74e"
down_revision: Union[str, None] = "4c40be4e690c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("bot_settings", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "anti_spam_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("1"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "anti_spam_max_requests",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("15"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "anti_spam_window_seconds",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("10"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "anti_spam_ban_seconds",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("60"),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("bot_settings", schema=None) as batch_op:
        batch_op.drop_column("anti_spam_ban_seconds")
        batch_op.drop_column("anti_spam_window_seconds")
        batch_op.drop_column("anti_spam_max_requests")
        batch_op.drop_column("anti_spam_enabled")
