"""Baseline: esquema completo de PADELBOOK PRO v1.0 (fases 1-5).

Es idempotente: crea solo lo que falte, así sirve tanto para una base de datos nueva
como para una que ya creó las tablas con la versión anterior. Los cambios futuros
van en revisiones nuevas (`alembic revision --autogenerate -m "..."`).

Revision ID: 0001
Revises:
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    from app.main import Base, ensure_columns
    Base.metadata.create_all(op.get_bind(), checkfirst=True)
    ensure_columns()

def downgrade():
    pass  # el baseline no se deshace: borraría todos los datos
