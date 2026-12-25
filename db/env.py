import os

from alembic import context
from sqlalchemy import create_engine

from etl.seed import DEFAULT_DATABASE_URL

url = os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL).replace("postgresql://", "postgresql+psycopg://", 1)
with create_engine(url).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
