from alembic import context

from app import models
from app.database import Base, engine


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Run migrations with a live database connection")
elif connection := context.config.attributes.get("connection"):
    run(connection)
else:
    with engine.connect() as connection:
        run(connection)
