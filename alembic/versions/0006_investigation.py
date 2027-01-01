"""Dernière enquête de l'agent sur un dossier.

Revision ID: 0006
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("decisions", sa.Column("investigation", sa.JSON()))


def downgrade() -> None:
    op.drop_column("decisions", "investigation")
