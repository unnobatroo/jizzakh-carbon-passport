"""What the API asks the database: which run, an area's rows, the steps in its line, its calculations."""

import psycopg
from fastapi import HTTPException

from api.answers import Figure


def figures(row: dict) -> dict:
    def figure(name: str, low: str, high: str) -> Figure:
        return Figure(value=row[name], low=row[low], high=row[high])

    return row | {
        "gross_scope1_tco2e": figure("gross_scope1_tco2e", "scope1_low_tco2e", "scope1_high_tco2e"),
        "gross_scope2_tco2e": figure("gross_scope2_tco2e", "scope2_low_tco2e", "scope2_high_tco2e"),
        "lulucf_net_flux_tco2e": figure("lulucf_net_flux_tco2e", "lulucf_low_tco2e", "lulucf_high_tco2e"),
        "net_territorial_tco2e": figure("net_territorial_tco2e", "uncertainty_low_tco2e", "uncertainty_high_tco2e"),
        "tier_breakdown_pct": row["tier_breakdown_json"],
    }


def find_run(conn: psycopg.Connection, tag: str) -> dict:
    run = conn.execute("SELECT * FROM inventory_runs WHERE %(tag)s IN ('latest', version_tag) ORDER BY id DESC LIMIT 1",
                       {"tag": tag}).fetchone()
    if not run:
        raise HTTPException(404, f"no inventory run '{tag}'")
    return run


# shortcut: an assumed output is recognised by its evidence text; give observations a flag when a second plant needs one.
NOTES = """
WITH obs AS (
    SELECT u.id AS district_id, u.parent_id, o.year, o.scope, o.subsector, o.mass_t, o.is_series_break, o.series_method, o.source_ref, s.name AS plant,
           lag(o.mass_t) OVER (PARTITION BY o.point_source_id, o.scope, o.subsector ORDER BY o.year) AS before
    FROM activity_observations o
    LEFT JOIN point_source_districts p USING (point_source_id) LEFT JOIN point_sources s ON s.id = o.point_source_id
    JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, p.district_id) AND u.unit_type = 'district'
    WHERE o.inventory_run_id = %(run)s AND o.missing_reason IS NULL
), kinds AS (
    SELECT 'series_break' AS kind, * FROM obs WHERE is_series_break
    UNION ALL SELECT 'assumed_output', * FROM obs WHERE plant IS NOT NULL AND source_ref LIKE '%%Mean of 2021-2023%%'
    UNION ALL SELECT 'estimated_output', * FROM obs WHERE plant IS NOT NULL AND series_method = 'spliced_surrogate' AND mass_t > 0
    UNION ALL SELECT 'kiln_opened', * FROM obs WHERE subsector = 'cement_process' AND before = 0 AND mass_t > 0
    UNION ALL SELECT 'kiln_stopped', * FROM obs WHERE subsector = 'cement_process' AND before > 0 AND mass_t = 0
)
SELECT unit_id, kind, min(year) AS year, max(year) AS year_to,
       -- A kiln that opens or stops moves the plant's electricity too.
       CASE WHEN kind LIKE 'kiln%%' THEN ARRAY['scope_1', 'scope_2'] ELSE array_agg(DISTINCT scope) END AS scopes,
       array_agg(DISTINCT subsector) AS subsectors, plant
FROM kinds CROSS JOIN LATERAL (VALUES (district_id), (parent_id)) m (unit_id)
GROUP BY unit_id, kind, plant, CASE WHEN kind LIKE '%%_output' THEN 0 ELSE year END ORDER BY 1, 3
"""


def series_notes(conn: psycopg.Connection, run_id: int) -> dict[int, list[dict]]:
    found: dict[int, list[dict]] = {}
    for row in conn.execute(NOTES, {"run": run_id}).fetchall():
        found.setdefault(row["unit_id"], []).append(row)
    return found


def load(conn: psycopg.Connection, code: str, tag: str, year: int | None = None) -> tuple[dict, dict, list[dict]]:
    unit = conn.execute("SELECT * FROM spatial_units WHERE code = %s", [code]).fetchone()
    if not unit:
        raise HTTPException(404, f"no area with code {code}")
    run = find_run(conn, tag)
    table = "carbon_passports" if run["is_published"] else "passport_values"
    rows = conn.execute(f"SELECT p.*, l.ndvi_p90 FROM {table} p LEFT JOIN land_cover_metrics l USING (inventory_run_id, spatial_unit_id, year) "
                        "WHERE inventory_run_id = %s AND spatial_unit_id = %s "
                        "AND (%s::int IS NULL OR year = %s) ORDER BY year", [run["id"], unit["id"], year, year]).fetchall()
    if not rows:
        raise HTTPException(404, f"run '{run['version_tag']}' has nothing for {code}" + (f" in {year}" if year else ""))
    return unit, run, rows


COMPONENTS = """
WITH obs AS (
    SELECT u.id AS district_id, u.parent_id, s.name AS plant, o.*, coalesce(o.mass_t * g.gwp100, o.emissions_tco2e) AS tco2e, g.gwp100
    FROM activity_observations o LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = %(ar)s
    LEFT JOIN point_source_districts p USING (point_source_id) LEFT JOIN point_sources s ON s.id = o.point_source_id
    JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, p.district_id) AND u.unit_type <> 'region'
    WHERE o.inventory_run_id = %(run)s AND o.year = %(year)s AND o.missing_reason IS NULL
), here AS (
    SELECT * FROM obs WHERE %(unit)s IN (district_id, parent_id)
), regional AS (
    SELECT scope, subsector, gas, sum(activity_value) AS activity FROM obs WHERE allocation_method IS NOT NULL GROUP BY 1, 2, 3
), by_gas AS (
    SELECT scope, subsector, gas, emission_factor_id, sum(activity_value) AS activity, min(activity_unit) AS unit,
           min(allocation_method) AS shared_by, max(plant) AS plant, sum(mass_t) AS mass, min(gwp100) AS gwp100, sum(tco2e) AS tco2e
    FROM here GROUP BY 1, 2, 3, 4, point_source_id
), calculations AS (
    SELECT scope, subsector, jsonb_agg(jsonb_build_object(
        'gas', b.gas, 'plant', b.plant, 'activity_value', b.activity, 'activity_unit', b.unit, 'region_activity', r.activity, 'shared_by', b.shared_by,
        'gwp100', b.gwp100, 'tco2e', b.tco2e,
        'factor', CASE WHEN abs(b.activity * f.value - b.mass) <= 0.001 * abs(b.mass) THEN jsonb_build_object(
            'value', f.value, 'unit', f.unit, 'source_ref', f.source_ref, 'is_placeholder_default', f.is_placeholder_default) END
        ) ORDER BY abs(b.tco2e) DESC) AS calculations
    FROM by_gas b LEFT JOIN regional r USING (scope, subsector, gas) LEFT JOIN emission_factors f ON f.id = b.emission_factor_id GROUP BY 1, 2
)
SELECT h.scope, h.gpc_sector, h.subsector, sum(h.tco2e) AS tco2e, min(h.data_tier) AS data_tier,
       array_agg(DISTINCT h.series_method) AS series_methods, bool_or(h.is_series_break) AS is_series_break,
       array_agg(DISTINCT h.source_ref) AS sources, c.calculations,
       coalesce(jsonb_agg(DISTINCT jsonb_build_object('source_key', s.source_key, 'url', s.url, 'licence', s.licence, 'retrieved_at', s.retrieved_at))
                FILTER (WHERE s.id IS NOT NULL), '[]') AS files
FROM here h JOIN calculations c USING (scope, subsector) LEFT JOIN source_snapshots s ON s.id = h.snapshot_id
GROUP BY h.scope, h.gpc_sector, h.subsector, c.calculations ORDER BY h.scope, abs(sum(h.tco2e)) DESC
"""

# Ranges are added as in the view passport_values: linearly within a subsector, in quadrature between them, and a plant's output
# range linearly over the plant's rows. to_jsonb, because the site can be deployed before migration 002 has added the columns.
# shortcut: a plant's output range is added within one part only, until a plant other than a cement plant has one.
PARTS = """
WITH by_subsector AS (
SELECT m.unit_id, o.year, o.scope, CASE WHEN o.subsector LIKE 'cement%%' THEN 'cement' WHEN o.scope = 'scope_1' THEN o.gpc_sector ELSE o.subsector END AS part,
       sum(v.e) FILTER (WHERE x.output_of IS NULL) AS e, sum(abs(v.e) * x.low / 100) AS lo, sum(abs(v.e) * x.high / 100) AS hi
FROM activity_observations o LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = %(ar)s
LEFT JOIN point_source_districts p USING (point_source_id)
JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, p.district_id) AND u.unit_type <> 'region'
CROSS JOIN LATERAL (VALUES (u.id, coalesce(o.allocation_uncertainty_pct, 0)), (u.parent_id, 0)) m (unit_id, share_pct)
CROSS JOIN LATERAL (SELECT coalesce(o.mass_t * g.gwp100, o.emissions_tco2e) AS e) v
CROSS JOIN LATERAL (SELECT sqrt(o.uncertainty_low_pct ^ 2 + m.share_pct ^ 2) AS low, sqrt(o.uncertainty_high_pct ^ 2 + m.share_pct ^ 2) AS high,
                           coalesce((to_jsonb(o) ->> 'output_low_pct')::float, 0) AS out_low, coalesce((to_jsonb(o) ->> 'output_high_pct')::float, 0) AS out_high) r
CROSS JOIN LATERAL (
    SELECT NULL::bigint AS output_of, sqrt(CASE WHEN o.scope = 'lulucf' THEN r.low ELSE least(r.low, 100) END ^ 2 - r.out_low ^ 2) AS low, sqrt(r.high ^ 2 - r.out_high ^ 2) AS high
    UNION ALL SELECT o.point_source_id, r.out_low, r.out_high WHERE r.out_low > 0 OR r.out_high > 0
) x
WHERE o.inventory_run_id = %(run)s AND o.missing_reason IS NULL
GROUP BY m.unit_id, o.year, o.scope, part, x.output_of, CASE WHEN x.output_of IS NULL THEN o.gpc_sector END, CASE WHEN x.output_of IS NULL THEN o.subsector END
)
SELECT unit_id, year, scope, part, sum(e) AS tco2e, sum(e) - sqrt(sum(lo * lo)) AS low, sum(e) + sqrt(sum(hi * hi)) AS high
FROM by_subsector GROUP BY 1, 2, 3, 4 HAVING sum(e) <> 0 ORDER BY 1, 2, 3, 4
"""
