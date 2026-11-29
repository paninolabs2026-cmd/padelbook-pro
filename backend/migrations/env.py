"""Entorno de Alembic · PADELBOOK PRO (Panino Labs)."""
import os
from logging.config import fileConfig
from alembic import context
from sqlalchemy import create_engine

config = context.config
if config.config_file_name: fileConfig(config.config_file_name)

from app.main import Base, DB_URL  # noqa: E402  (importa también todos los modelos)
target_metadata = Base.metadata

def run_migrations_online():
    engine = create_engine(os.getenv("DATABASE_URL", DB_URL))
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, render_as_batch=conn.dialect.name == "sqlite")
        with context.begin_transaction():
            context.run_migrations()

def run_migrations_offline():
    context.configure(url=os.getenv("DATABASE_URL", DB_URL), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()

run_migrations_offline() if context.is_offline_mode() else run_migrations_online()
