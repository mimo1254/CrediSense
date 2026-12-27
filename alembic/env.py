"""Alembic : l'URL vient de DATABASE_URL (ou de l'option passée par les tests)."""
from alembic import context

from app.config import get_settings
from app.db.models import Base
from app.db.session import build_engine

url = context.config.get_main_option("sqlalchemy.url") or get_settings().database_url

with build_engine(url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
