"""Sécurité par ligne sur Postgres (Supabase).

Sans politique, les rôles publics « anon » et « authenticated » ne lisent ni n'écrivent
rien par l'API de données. L'application, propriétaire des tables, n'est pas concernée.

Revision ID: 0004
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

TABLES = ("decisions", "documents", "events", "identifiers", "alembic_version")


def _set(state: str) -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} {state} ROW LEVEL SECURITY")


def upgrade() -> None:
    _set("ENABLE")


def downgrade() -> None:
    _set("DISABLE")
