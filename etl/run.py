"""Build one unpublished inventory run for all 13 districts: `python -m etl.run [--refresh] [--tag NAME]`.

The sums are in etl/sectors.py. This file reads the sources, writes the rows and prints the check table.
"""

import argparse
from datetime import UTC, datetime

import psycopg
from psycopg.rows import dict_row

from etl import boundaries, cement, indicators, land_cover, sectors, siat, snapshots
from etl.inputs import Inputs
from etl.observations import Rows
from etl.run_notes import METHODOLOGY
from etl.seed import database_url, seed
from etl.shares import YEARS


def build(conn: psycopg.Connection, tag: str) -> int:
    snapshot_ids = snapshots.register(conn)
    boundaries.load(conn, snapshot_ids[boundaries.FILE])
    data = Inputs.load(conn, snapshot_ids)
    [run_id] = conn.execute(
        "INSERT INTO inventory_runs (version_tag, gwp_ar_version, boundary_set, methodology_notes) "
        "VALUES (%s, 'AR5', %s, %s) RETURNING id",
        [tag, boundaries.BOUNDARY_SET, METHODOLOGY],
    ).fetchone()

    kilns = cement.load(
        YEARS,
        data.factor("natural_gas_heat_content"),
        data.factor("natural_gas", "CO2"),
        {year: factor["value"] for year, factor in data.grid.items()},
    )
    districts = sorted(data.weights["population"](YEARS[0]))
    sites = conn.execute("SELECT name, subsector FROM point_sources WHERE subsector <> 'cement'").fetchall()

    out = Rows(data.weights)
    sectors.fuels(data, out, kilns)
    sectors.electricity(data, out, kilns)
    sectors.transport(data, out)
    sectors.waste(data, out)
    sectors.livestock(data, out)
    sectors.fertiliser(data, out)
    sectors.orchards(data, out)
    sectors.forest(data, out)
    sectors.cropland(districts, out)
    sectors.cement_plants(data, out, kilns)
    sectors.not_estimated(districts, sites, out)
    out.write(conn, run_id)
    indicators.write(conn, run_id, data)
    return run_id


def table(conn: psycopg.Connection, run_id: int, year: int) -> str:
    """The check table: tonnes CO2e, with ranges for Scope 1 and net."""
    rows = conn.cursor(row_factory=dict_row).execute(
        "SELECT u.name_en, p.* FROM passport_values p JOIN spatial_units u ON u.id = p.spatial_unit_id "
        "WHERE inventory_run_id = %s AND year = %s ORDER BY u.unit_type = 'region', gross_scope1_tco2e DESC",
        [run_id, year],
    )

    def kt(tonnes: float) -> str:
        return f"{tonnes / 1000:,.0f}"

    lines = [
        f"{year}, thousand tonnes CO2e{'':10}Scope 1    (range)        Scope 2  Land use     Net    (range)       t/person"
    ]
    for p in rows:
        scope1_range = f"{kt(p['scope1_low_tco2e'])}-{kt(p['scope1_high_tco2e'])}"
        net_range = f"{kt(p['uncertainty_low_tco2e'])}-{kt(p['uncertainty_high_tco2e'])}"
        lines.append(
            f"{p['name_en'][:32]:32} {kt(p['gross_scope1_tco2e']):>8} {scope1_range:>14} "
            f"{kt(p['gross_scope2_tco2e']):>10} {p['lulucf_net_flux_tco2e'] / 1000:>9.1f} "
            f"{kt(p['net_territorial_tco2e']):>8} {net_range:>14} {p['tco2e_per_capita']:>8.1f}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="download every source again first (about a minute, needs --group satellite)",
    )
    parser.add_argument("--tag", default=f"baseline-{datetime.now(UTC):%Y%m%d-%H%M%S}")
    parser.add_argument("--if-missing", action="store_true", help="do nothing when a run with this tag exists")
    args = parser.parse_args()
    if args.refresh:
        siat.refresh()
        boundaries.refresh()
        land_cover.refresh()
    with psycopg.connect(database_url()) as connection:
        if (
            args.if_missing
            and connection.execute("SELECT 1 FROM inventory_runs WHERE version_tag = %s", [args.tag]).fetchone()
        ):
            print(f"Run '{args.tag}' is already there")
            raise SystemExit(0)
        seed(connection)
        new_run = build(connection, args.tag)
        print(f"Run {new_run}, '{args.tag}', unpublished\n")
        print(table(connection, new_run, YEARS[-1]))
