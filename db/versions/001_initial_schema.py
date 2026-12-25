"""Initial schema."""

from pathlib import Path

from alembic import op

revision = "001"
down_revision = None


def upgrade() -> None:
    sql = (Path(__file__).parents[1] / "001_initial_schema.sql").read_text()
    op.get_bind().connection.driver_connection.execute(sql)
