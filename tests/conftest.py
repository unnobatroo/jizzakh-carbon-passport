import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import psycopg
import pytest
from fastapi.testclient import TestClient

from api.main import app, connection
from etl.run import build
from etl.seed import database_url as server_url
from etl.seed import seed

ROOT = Path(__file__).parents[1]
SERVER = server_url()


@pytest.fixture(scope="session")
def database_url():
    """A fresh database, migrated and seeded, dropped afterwards."""
    name = f"jcp_test_{os.getpid()}"
    url = urlunsplit(urlsplit(SERVER)._replace(path=f"/{name}"))
    with psycopg.connect(SERVER, autocommit=True) as admin:
        admin.execute(f"CREATE DATABASE {name}")
        try:
            subprocess.run(
                [sys.executable, "-m", "alembic", "-c", "db/alembic.ini", "upgrade", "head"],
                cwd=ROOT,
                env={**os.environ, "DATABASE_URL": url},
                check=True,
            )
            with psycopg.connect(url) as conn:
                seed(conn)
            yield url
        finally:
            admin.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture
def conn(database_url):
    """Each test runs in a transaction that is rolled back."""
    with psycopg.connect(database_url) as connection:
        yield connection
        connection.rollback()


@pytest.fixture(scope="session")
def live():
    """Real Jizzakh numbers saved by the discovery script."""
    return json.loads((ROOT / "discovery/results/sanity_check.json").read_text())


@pytest.fixture(scope="module")
def run(database_url):
    """One real run, rolled back at the end."""
    with psycopg.connect(database_url) as conn:
        yield conn, build(conn, "live")
        conn.rollback()


@pytest.fixture(scope="module")
def client(run):
    conn, _ = run
    app.dependency_overrides[connection] = lambda: conn
    conn.row_factory = psycopg.rows.dict_row
    yield TestClient(app)
    conn.row_factory = psycopg.rows.tuple_row
    app.dependency_overrides.clear()
