"""The steps shown to readers give the run's tonnes, and the workbook adds up to its passports."""

import csv
import io
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from etl import cement, workbook, workbook_words, workings
from etl.run import build
from etl.seed import load_factors
from etl.shares import YEARS


@pytest.fixture
def run(conn):
    return conn, build(conn, "workings")


def test_the_steps_give_every_row_of_the_run(run):
    conn, run_id = run
    factors = {year: load_factors(conn, year) for year in YEARS}
    rows = conn.execute(
        "SELECT u.code, p.name, o.year, o.subsector, o.gas, o.activity_value, coalesce(o.mass_t, o.emissions_tco2e), f.value, g.gwp100 "
        "FROM activity_observations o LEFT JOIN spatial_units u ON u.id = o.spatial_unit_id LEFT JOIN point_sources p ON p.id = o.point_source_id "
        "LEFT JOIN emission_factors f ON f.id = o.emission_factor_id LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = 'AR5' "
        "WHERE inventory_run_id = %s AND missing_reason IS NULL",
        [run_id],
    ).fetchall()
    regional = {}
    for _, _, year, subsector, gas, activity, *_ in rows:
        regional[year, subsector, gas] = regional.get((year, subsector, gas), 0) + (activity or 0)
    checked = 0
    for district, plant, year, subsector, gas, activity, tonnes, factor, gwp in rows:
        w = workings.working(factors[year], subsector, gas, year, district, plant)
        if w is None:
            assert tonnes == 0 or year == cement.SURVEY_YEAR and subsector != "cement_electricity", (subsector, year)
            continue
        checked += 1
        amount = activity
        if subsector == "forest":
            amount = workings.result(w.quantity)
        elif w.quantity:
            assert workings.result(w.quantity) == pytest.approx(
                activity if plant else regional[year, subsector, gas]
            ), (subsector, year)
        rate = workings.result(w.rate) if w.rate else factor
        if w.is_co2e and gas != "CO2e":
            rate /= gwp
        assert amount * rate == pytest.approx(tonnes, abs=1e-6), (subsector, gas, district or plant, year)
        for step in w.quantity + w.rate:
            assert all(
                step.name in n["steps"] and (not step.unit or step.unit in n["units"])
                for n in workbook_words.NAMES.values()
            ), step
    assert checked > 4000


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_the_workbook_agrees_with_the_passports(run, lang):
    """Only the stored results are read here; the formulas themselves were recalculated in LibreOffice when this was written."""
    conn, run_id = run
    columns = ("id", "version_tag", "created_at", "gwp_ar_version")
    found = dict(
        zip(
            columns,
            conn.execute(f"SELECT {', '.join(columns)} FROM inventory_runs WHERE id = %s", [run_id]).fetchone(),
            strict=True,
        )
    )
    book = zipfile.ZipFile(io.BytesIO(workbook.build(conn, found, lang)))
    sheet = book.read("xl/worksheets/sheet4.xml").decode()  # «Расчёт», Calculation: A year, L tonnes of CO2e
    total = sum(float(v) for v in re.findall(r'<c r="L\d+"[^>]*><f>[^<]*</f><v>([^<]+)</v>', sheet))
    stored = conn.execute(
        "SELECT sum(gross_scope1_tco2e + gross_scope2_tco2e + lulucf_net_flux_tco2e) FROM passport_values p "
        "JOIN spatial_units u ON u.id = p.spatial_unit_id WHERE inventory_run_id = %s AND unit_type = 'region'",
        [run_id],
    ).fetchone()[0]
    assert total == pytest.approx(stored)
    steps = book.read(
        "xl/worksheets/sheet5.xml"
    ).decode()  # «Шаги», Steps: every number in H has limits, and starts within them
    numbers = {cell: float(v) for cell, v in re.findall(r'<c r="(H\d+)"(?![^>]* t=)[^>]*><v>([^<]+)</v>', steps)}
    limits = {
        cell: ends
        for cell, *ends in re.findall(r'sqref="(H\d+)"><formula1>([^<]+)</formula1><formula2>([^<]+)</formula2>', steps)
    }
    assert numbers.keys() == limits.keys()
    assert all(
        numbers.get(low, low if low[0] == "H" else float(low))
        <= numbers[cell]
        <= (float(high) if high[0] != "L" else numbers[cell])
        for cell, (low, high) in limits.items()
    )


def test_a_run_on_replaced_factors_gets_no_calculation_that_does_not_give_its_figures(run):
    """After a new version of a factor, the steps would show the new one beside the old run's tonnes."""
    conn, run_id = run
    found = {"id": run_id, "version_tag": "workings", "created_at": datetime.now(UTC), "gwp_ar_version": "AR5"}
    before = load_factors(conn, 2025)
    growth, tonnes = (
        before["orchard_growth", None],
        conn.execute(
            "SELECT sum(mass_t), sum(activity_value) FROM activity_observations WHERE inventory_run_id = %s AND year = 2025 AND subsector = 'orchards'",
            [run_id],
        ).fetchone(),
    )
    conn.execute(
        "INSERT INTO emission_factors (sector, activity_type, value, unit, uncertainty_low_pct, uncertainty_high_pct, is_placeholder_default, source_ref, valid_from, version) "
        "VALUES ('lulucf', 'orchard_growth', %s, 'tC/ha/yr', 46, 46, true, 'test', 1990, 9)",
        [growth["value"] / 5],
    )
    old, new = (workings.working(f, "orchards", "CO2", 2025) for f in (before, load_factors(conn, 2025)))
    assert workings.still_give(old, "orchards", tonnes[1], None, tonnes[0], 1)
    assert not workings.still_give(new, "orchards", tonnes[1], None, tonnes[0], 1)
    with pytest.raises(workbook.OutdatedRun):
        workbook.build(conn, found)


def test_both_languages_name_the_same_things():
    ru, en = workbook_words.NAMES["ru"], workbook_words.NAMES["en"]
    assert ru.keys() == en.keys()
    assert all(ru[k].keys() == en[k].keys() for k in ru if k != "method")
    assert [(m["part"], bool(m["own"])) for m in ru["method"]] == [(m["part"], bool(m["own"])) for m in en["method"]]
    refs = {
        row["source_ref"]
        for row in csv.DictReader(
            (Path(__file__).parents[1] / "db/seeds/emission_factors.csv").read_text().splitlines()
        )
    } | {cement.DEFAULT_SOURCE, cement.GRID_SOURCE}
    assert not [
        c for c in map(workbook_words.citation, refs) if re.search(r"\b(Table|section|range|over|inventory|p)\b", c)
    ]
