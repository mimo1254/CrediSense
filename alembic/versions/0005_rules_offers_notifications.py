"""Réglages des règles, date d'approbation, e-mail du demandeur, journal des envois.

Revision ID: 0005
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("decisions", sa.Column("owner_email", sa.String(254)))
    op.add_column("decisions", sa.Column("approved_at", sa.DateTime(timezone=True)))
    op.create_table(
        "rule_settings",
        sa.Column("rule_id", sa.String(32), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("weight", sa.Double(), nullable=False),
        sa.Column("updated_by", sa.String(128), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("application_id", sa.String(64),
                  sa.ForeignKey("decisions.application_id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recipient", sa.String(254), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("body", sa.String(2000), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
    )
    op.create_index("ix_notifications_application_id", "notifications", ["application_id"])
    if op.get_bind().dialect.name == "postgresql":
        for table in ("rule_settings", "notifications"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("rule_settings")
    op.drop_column("decisions", "approved_at")
    op.drop_column("decisions", "owner_email")
