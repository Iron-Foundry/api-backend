"""frenzy community votes

Revision ID: 0089
Revises: 0088
Create Date: 2026-12-21
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0089"
down_revision = "0088"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "frenzy_votes",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "event_id",
            sa.BigInteger(),
            sa.ForeignKey("frenzy_events.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("voter_discord_id", sa.BigInteger(), nullable=False),
        sa.Column("nominee_rsn", sa.Text(), nullable=False),
        sa.Column(
            "voted_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "event_id", "category", "voter_discord_id", name="uq_frenzy_vote"
        ),
        sa.CheckConstraint(
            "category IN ('luckiest_spoon', 'rate_champion', 'hardest_grinder', "
            "'best_vibe')",
            name="ck_frenzy_vote_category",
        ),
    )
    op.create_index(
        "ix_frenzy_votes_event_category", "frenzy_votes", ["event_id", "category"]
    )


def downgrade() -> None:
    op.drop_index("ix_frenzy_votes_event_category", table_name="frenzy_votes")
    op.drop_table("frenzy_votes")
