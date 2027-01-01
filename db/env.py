import re

from alembic import context
from sqlalchemy import create_engine

from etl.seed import database_url

url = re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", database_url())
with create_engine(url).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
