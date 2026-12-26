import os
import re

from alembic import context
from sqlalchemy import create_engine

from etl.seed import DEFAULT_DATABASE_URL

url = re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL))
with create_engine(url).connect() as connection:
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()
