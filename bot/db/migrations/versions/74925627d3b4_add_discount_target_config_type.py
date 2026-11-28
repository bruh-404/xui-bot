from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "74925627d3b4"
down_revision: Union[str, None] = "38cde6e4f74e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("discount_codes", schema=None) as batch_op:
        batch_op.add_column(sa.Column("target_config_type_id", sa.Integer(), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_discount_codes_target_config_type_id"),
            ["target_config_type_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_discount_codes_target_config_type",
            "config_types",
            ["target_config_type_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("discount_codes", schema=None) as batch_op:
        batch_op.drop_constraint("fk_discount_codes_target_config_type", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_discount_codes_target_config_type_id"))
        batch_op.drop_column("target_config_type_id")
