"""Dated copies of every source file, kept in `data/snapshots/` so that a run can be repeated offline.

`index.json` records where each file came from, when, and its checksum. A file that no longer matches its checksum
stops the run. Refreshing is deliberate: `python -m etl.run --refresh`.
"""

import csv
import hashlib
import io
import json
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import psycopg

ROOT = Path(__file__).parents[1]
FOLDER = ROOT / "data/snapshots"


def index(folder: Path = FOLDER) -> dict[str, dict]:
    path = folder / "index.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save(name: str, url: str, licence: str, data: bytes, folder: Path = FOLDER) -> None:
    """Store a file. Unchanged content keeps its first date."""
    entries, digest = index(folder), hashlib.sha256(data).hexdigest()
    if entries.get(name, {}).get("sha256") == digest:
        return
    (folder / name).write_bytes(data)
    entries[name] = {
        "url": url,
        "licence": licence,
        "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sha256": digest,
    }
    (folder / "index.json").write_text(json.dumps(dict(sorted(entries.items())), indent=1), encoding="utf-8")


def download(name: str, url: str, licence: str, folder: Path = FOLDER) -> None:
    with urllib.request.urlopen(url, timeout=120) as response:
        save(name, url, licence, response.read(), folder)


def read(name: str, folder: Path = FOLDER) -> bytes:
    data = (folder / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != index(folder)[name]["sha256"]:
        raise ValueError(f"{name} differs from its recorded checksum")
    return data


def rows(name: str) -> list[dict[str, str]]:
    """A stored CSV file, a dictionary for each line."""
    return list(csv.DictReader(io.StringIO(read(name).decode("utf-8-sig"))))


def to_csv(rows: list[dict]) -> bytes:
    """Derived tables are stored with two decimals."""
    text = io.StringIO()
    writer = csv.DictWriter(text, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows({k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()} for row in rows)
    return text.getvalue().encode()


def register(conn: psycopg.Connection, folder: Path = FOLDER) -> dict[str, int]:
    """Check every stored file and return its source_snapshots id."""
    ids = {}
    for name, row in index(folder).items():
        read(name, folder)
        conn.execute(
            "INSERT INTO source_snapshots (source_key, url, retrieved_at, sha256, licence, storage_path) "
            "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            [name, row["url"], row["retrieved_at"], row["sha256"], row["licence"], f"data/snapshots/{name}"],
        )
        ids[name] = conn.execute(
            "SELECT id FROM source_snapshots WHERE source_key = %s AND sha256 = %s", [name, row["sha256"]]
        ).fetchone()[0]
    return ids
