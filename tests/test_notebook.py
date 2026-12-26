import importlib.util
import io
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

import pytest

from tests.test_run import client, run  # noqa: F401  (one inventory, and the API over it)

ROOT = Path(__file__).parents[1]


@pytest.fixture
def notebook(client, monkeypatch):  # noqa: F811
    """The notebook with the API answering inside the test. `asked` replaces the area and year its page opens with."""
    asked = {}

    def answer(address):
        path = address.removeprefix("http://localhost:8000")
        if "/passports/" in path:
            path = f"/api/v1/passports/{asked['area']}?year={asked['year']}"
        return io.BytesIO(json.dumps(client.get(path).raise_for_status().json()).encode())

    monkeypatch.setattr(urllib.request, "urlopen", answer)
    spec = importlib.util.spec_from_file_location("passport_notebook", ROOT / "notebook/passport.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def open_at(area, year):
        asked.update(area=area, year=year)
        return module.app.run()[1]
    return open_at


@pytest.mark.parametrize(("area", "year"), [("1708", 2015), ("1708209", 2017), ("1708235", 2024), ("1708", 2025)])
def test_the_notebook_works_out_the_passport(notebook, area, year):
    found = notebook(area, year)
    for row, now in zip(found["rows"], found["after"], strict=True):
        assert now == pytest.approx(row["before"], rel=1e-6, abs=1e-3), row["title"]
    for scope, figure in (("scope_1", "gross_scope1_tco2e"), ("scope_2", "gross_scope2_tco2e"), ("lulucf", "lulucf_net_flux_tco2e")):
        total = sum(v for row, v in zip(found["rows"], found["after"]) if row["scope"] == scope)
        assert total == pytest.approx(found["passport"][figure]["value"], abs=0.01)


def test_the_page_holds_the_notebook_as_it_is_now():
    page = (ROOT / "web/public/notebook.html").read_text()
    source = (ROOT / "notebook/passport.py").read_text()
    code = re.search(r"<marimo-code[^>]*>(.*?)</marimo-code>", page, re.DOTALL)[1]
    def words(text): return re.sub(r"[\s,]", "", text)  # marimo lays the lines out its own way
    assert words(urllib.parse.unquote(code)) == words(source), "run sh notebook/export.sh"


def test_the_notebook_uses_the_colours_of_the_page():
    parts = (ROOT / "web/src/parts.ts").read_text()
    for part, colour in re.findall(r'"(\w+)": \(t\([^)]*\), "(#\w{6})"\)', (ROOT / "notebook/passport.py").read_text()):
        assert part in ("lulucf", "scope_2") or re.search(rf'{part}: .*colour: "{colour}"', parts), part
