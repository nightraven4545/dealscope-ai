from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from alembic import context
from app.db import database_url
from app.models import Base

config = context.config


def migrate(**options):
    context.configure(target_metadata=Base.metadata, **options)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    migrate(dialect_name="postgresql", literal_binds=True)
elif connection := config.attributes.get("connection"):
    migrate(connection=connection)
else:
    url = config.attributes.get("database_url") or database_url()
    engine = create_engine(url, poolclass=NullPool, hide_parameters=True)
    with engine.connect() as connection:
        migrate(connection=connection)
