"""The page where a reader changes the numbers must start from the passport's own tonnes."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js 22.18 or later")


def work_out(passports):
    return json.loads(
        subprocess.run(
            ["node", Path(__file__).with_name("recalculate.mjs")],
            input=json.dumps(passports),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )


def test_rows_without_steps_or_factor_keep_their_tonnes(client):
    """An older run may rest on files that have changed since: then the API gives neither."""
    passport = client.get("/api/v1/passports/1708218?year=2022").json()
    for c in (c for component in passport["components"] for c in component["calculations"]):
        c |= {"quantity": [], "rate": [], "factor": None}
    [rows] = work_out([passport])
    assert all(row["now"] == row["was"] for row in rows)


def test_the_page_works_out_every_passport(client):
    areas = client.get("/api/v1/passports").json()["units"]
    passports = [
        client.get(f"/api/v1/passports/{a['unit']['code']}?year={y['year']}").json() for a in areas for y in a["years"]
    ]
    for passport, rows in zip(passports, work_out(passports), strict=True):
        where = passport["unit"]["name_en"], passport["year"]
        for row in rows:
            assert row["now"] == pytest.approx(row["was"], rel=1e-6, abs=1e-3), (*where, row["subsector"])
        for scope, figure in (
            ("scope_1", "gross_scope1_tco2e"),
            ("scope_2", "gross_scope2_tco2e"),
            ("lulucf", "lulucf_net_flux_tco2e"),
        ):
            assert sum(r["now"] for r in rows if r["scope"] == scope) == pytest.approx(
                passport[figure]["value"], abs=0.01
            ), (*where, scope)
        for i in (i for r in rows for i in r["inputs"] if not i["isFixed"]):
            assert max(i["min"], i["over"] or 0) <= i["value"] * (1 + 1e-5) and i["value"] <= i["max"] * (1 + 1e-5), (
                *where,
                i,
            )
            assert i["min"] > 0 or i["op"] != "/", (*where, i)
        assert all(abs(r["most"]) < 1e12 for r in rows), where
        # One key is one number, and the grid factor is the same field for the grid and for every plant.
        inputs = [i for r in rows for i in r["inputs"]]
        assert len({i["key"] for i in inputs}) == len({(i["key"], i["value"], i["unit"]) for i in inputs}), where
        assert len({i["key"] for i in inputs if i["name"] == "grid_factor"}) == 1, where
        people = {i["value"]: i["key"] for i in inputs if i["unit"] == "people" and i["name"].startswith("household")}
        assert all(
            i["key"] == people[i["value"]] for i in inputs if i["name"] == "residents" and i["value"] in people
        ), where
        cows = {
            i["key"]
            for i in inputs
            if i["name"] == "cows" or i["name"].startswith("enteric_dairy") and i["unit"] == "head"
        }
        assert len(cows) == 1, where
        for row in rows:
            if row["subsector"] == "grid_electricity":
                assert row["doubled"] == pytest.approx(2 * row["now"]), where
