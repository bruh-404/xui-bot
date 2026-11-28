from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "7427085293e6"
down_revision: Union[str, None] = "7bbac8a7d14c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "required_channels",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(length=128), nullable=True),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("invite_link", sa.String(length=512), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("required_channels", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_required_channels_chat_id"), ["chat_id"], unique=True)

    op.create_table(
        "reward_campaigns",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("campaign_type", sa.String(length=32), nullable=False),
        sa.Column("reward_discount_type", sa.String(length=16), nullable=False),
        sa.Column("reward_value", sa.Integer(), nullable=False),
        sa.Column("reward_config_type_id", sa.Integer(), nullable=True),
        sa.Column("reward_allowed_package_ids", sa.String(length=256), nullable=True),
        sa.Column("reward_valid_hours", sa.Integer(), nullable=False),
        sa.Column("threshold", sa.Integer(), nullable=False),
        sa.Column("min_amount_toman", sa.BigInteger(), nullable=False),
        sa.Column("channels_json", sa.Text(), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lock_until_used", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["reward_config_type_id"], ["config_types.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("reward_campaigns", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_reward_campaigns_campaign_type"), ["campaign_type"], unique=False
        )

    op.create_table(
        "campaign_credits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("beneficiary_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("source_key", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["reward_campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "source_key", name="uq_camp_credit_src"),
    )
    with op.batch_alter_table("campaign_credits", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_campaign_credits_beneficiary_tg_id"),
            ["beneficiary_tg_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_campaign_credits_campaign_id"), ["campaign_id"], unique=False
        )

    op.create_table(
        "campaign_progress",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("customer_tg_id", sa.BigInteger(), nullable=False),
        sa.Column("progress_count", sa.Integer(), nullable=False),
        sa.Column("active_discount_id", sa.Integer(), nullable=True),
        sa.Column("claims_count", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["reward_campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_tg_id"], ["customers.telegram_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "customer_tg_id", name="uq_camp_prog_user"),
    )
    with op.batch_alter_table("campaign_progress", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_campaign_progress_campaign_id"), ["campaign_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_campaign_progress_customer_tg_id"), ["customer_tg_id"], unique=False
        )

    with op.batch_alter_table("bot_settings", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "force_join_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            )
        )

    with op.batch_alter_table("discount_codes", schema=None) as batch_op:
        batch_op.add_column(sa.Column("allowed_package_ids", sa.String(length=256), nullable=True))
        batch_op.add_column(sa.Column("campaign_id", sa.Integer(), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_discount_codes_campaign_id"), ["campaign_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("discount_codes", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_discount_codes_campaign_id"))
        batch_op.drop_column("campaign_id")
        batch_op.drop_column("allowed_package_ids")

    with op.batch_alter_table("bot_settings", schema=None) as batch_op:
        batch_op.drop_column("force_join_enabled")

    with op.batch_alter_table("campaign_progress", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_campaign_progress_customer_tg_id"))
        batch_op.drop_index(batch_op.f("ix_campaign_progress_campaign_id"))

    op.drop_table("campaign_progress")
    with op.batch_alter_table("campaign_credits", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_campaign_credits_campaign_id"))
        batch_op.drop_index(batch_op.f("ix_campaign_credits_beneficiary_tg_id"))

    op.drop_table("campaign_credits")
    with op.batch_alter_table("reward_campaigns", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_reward_campaigns_campaign_type"))

    op.drop_table("reward_campaigns")
    with op.batch_alter_table("required_channels", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_required_channels_chat_id"))

    op.drop_table("required_channels")
