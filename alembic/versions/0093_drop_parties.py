"""drop parties

Revision ID: 0093
Revises: 0092
Create Date: 2026-12-26
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0093"
down_revision = "0092"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("party_notification_preferences")
    op.drop_table("party_chat_messages")
    op.drop_table("party_members")
    op.drop_table("parties")


def downgrade() -> None:
    _create_parties()
    _create_party_members()
    _create_party_chat_messages()
    op.create_table(
        "party_notification_preferences",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("category_ids", JSONB(), nullable=False, server_default="[]"),
        sa.PrimaryKeyConstraint("user_id"),
    )


def _create_parties() -> None:
    op.create_table(
        "parties",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("leader_id", sa.Text(), nullable=False),
        sa.Column("leader_username", sa.Text(), nullable=False),
        sa.Column("leader_rsn", sa.Text(), nullable=True),
        sa.Column("activity", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("vibe", sa.Text(), nullable=False, server_default="chill"),
        sa.Column("max_size", sa.Integer(), nullable=False),
        sa.Column("hub_code", sa.Text(), nullable=False),
        sa.Column("discord_message_id", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="open"),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("scheduled_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column(
            "notification_category_ids", JSONB(), nullable=False, server_default="[]"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_parties_status", "parties", ["status"])
    op.create_index("ix_parties_expires_at", "parties", ["expires_at"])


def _create_party_members() -> None:
    op.create_table(
        "party_members",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("party_id", sa.Text(), nullable=False),
        sa.Column("user_id", sa.Text(), nullable=False),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("rsn", sa.Text(), nullable=True),
        sa.Column("joined_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["party_id"], ["parties.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("party_id", "user_id"),
    )
    op.create_index("ix_party_members_party_id", "party_members", ["party_id"])


def _create_party_chat_messages() -> None:
    op.create_table(
        "party_chat_messages",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("party_id", sa.Text(), nullable=False),
        sa.Column("user_id", sa.Text(), nullable=False),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("rsn", sa.Text(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sent_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["party_id"], ["parties.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_party_chat_messages_party_sent",
        "party_chat_messages",
        ["party_id", "sent_at"],
    )
