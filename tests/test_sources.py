"""Reading the stored source files. No network needed."""

import pytest

from etl import cement, siat, snapshots


def table(header, *rows):
    return "\n".join([f"Code,Klassifikator,{header}", *rows]).encode()


def test_siat_zero_means_missing_unless_the_districts_add_up():
    t = siat.parse(table("2023,2022,2021", "1708,R,30,30,30", "1708201,A,30,0,20", "1708204,B,0,0,0"))
    assert t.districts["1708204"] == {2023: 0}  # A alone makes the total, so B's zero is real
    assert t.districts["1708201"] == {2023: 30}  # 2022 is all zeros, 2021 adds up to 20 of 30
    assert t.region == {2023: 30, 2022: 30, 2021: 30}


def test_siat_years_follow_the_header_not_the_position():
    t = siat.parse(table("2020,2010,2015", "1708,R,3,1,2"))
    assert t.region == {2020: 3, 2010: 1, 2015: 2}


def test_the_latest_quarter_stands_for_its_year():
    assert siat.parse(table("2026-Q4,2026-Q3", "1708,R,4,3")).region == {2026: 4}
    assert siat.parse(table("2026-Q3,2026-Q4", "1708,R,3,0.0")).region == {2026: 3}  # not published yet
    assert siat.parse(table("2026,2026-Q1", "1708,R,9,2")).region == {2026: 9}
    # a district's real zero in the full year is not filled from a quarter
    assert siat.parse(table("2026-Q3,2026", "1708,R,90,100", "1708201,A,10,0", "1708204,B,80,100")).districts == {
        "1708201": {2026: 0},
        "1708204": {2026: 100},
    }


def test_zomin_and_zarbdor_are_rebuilt_on_todays_boundaries():
    old = {siat.ZOMIN: {2017: 90, 2018: 60}, siat.ZARBDOR: {2017: 10, 2018: 40}}
    new = siat.on_current_boundaries(old)
    assert new[siat.ZOMIN] == {2017: 60, 2018: 60}
    assert new[siat.ZARBDOR] == {2017: 40, 2018: 40}


def test_a_changed_source_file_is_refused(tmp_path):
    snapshots.save("a.csv", "https://example.org", "test", b"1", tmp_path)
    assert snapshots.read("a.csv", tmp_path) == b"1"
    (tmp_path / "a.csv").write_bytes(b"2")
    with pytest.raises(ValueError, match="checksum"):
        snapshots.read("a.csv", tmp_path)


def test_kiln_fuel_in_the_survey_is_not_natural_gas():
    h = cement.survey()[cement.HUAXIN]
    terajoules = h["cement_kt"] * h["clinker_ratio"] * h["kcal_per_kg_clinker"] * 4.184 / 1000
    assert h["fuel_kt"] * 1000 / terajoules > 90  # t CO2 per TJ: gas is 56, coal about 96
