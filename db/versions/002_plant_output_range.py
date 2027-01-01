"""The range of a plant's output, shared by its rows."""

from pathlib import Path

from alembic import op

revision = "002"
down_revision = "001"


def upgrade() -> None:
    sql = (Path(__file__).parents[1] / "002_plant_output_range.sql").read_text()
    op.get_bind().connection.driver_connection.execute(sql)
