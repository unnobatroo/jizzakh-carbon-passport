"""The repository must work without a Google account."""

import pytest

from discovery import gee_check


def test_earth_engine_check_stops_without_a_project(monkeypatch):
    monkeypatch.delenv("GEE_PROJECT_ID", raising=False)
    with pytest.raises(SystemExit, match="GEE_PROJECT_ID is not set"):
        gee_check.main()
