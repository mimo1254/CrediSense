"""Cycle de vie du dossier : étape, propriétaire, journal, identifiants hachés.

Revision ID: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "decisions",
        sa.Column("stage", sa.String(16), nullable=False, server_default="verification"),
    )
    op.add_column("decisions", sa.Column("stage_since", sa.DateTime(timezone=True)))
    op.add_column("decisions", sa.Column("owner", sa.String(128)))
    op.create_index("ix_decisions_owner", "decisions", ["owner"])
    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("application_id", sa.String(64),
                  sa.ForeignKey("decisions.application_id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(128), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("text", sa.String(1000), nullable=False),
        sa.Column("visible_to_client", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_events_application_id", "events", ["application_id"])
    op.create_table(
        "identifiers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("application_id", sa.String(64),
                  sa.ForeignKey("decisions.application_id"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
    )
    op.create_index("ix_identifiers_digest", "identifiers", ["digest"])


def downgrade() -> None:
    op.drop_table("identifiers")
    op.drop_table("events")
    op.drop_index("ix_decisions_owner", "decisions")
    for column in ("owner", "stage_since", "stage"):
        op.drop_column("decisions", column)
