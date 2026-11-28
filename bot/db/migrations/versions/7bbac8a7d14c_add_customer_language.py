from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "7bbac8a7d14c"
down_revision: Union[str, None] = "74925627d3b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("customers", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "language",
                sa.String(length=8),
                nullable=False,
                server_default=sa.text("'fa'"),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("customers", schema=None) as batch_op:
        batch_op.drop_column("language")
