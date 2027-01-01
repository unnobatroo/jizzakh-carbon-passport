-- A plant's rows of one year share one output estimate, so its error moves them together: added linearly within the plant
-- and the scope, in quadrature with everything else. What is left of each row's range is added as before.

ALTER TABLE activity_observations
    -- The part of uncertainty_low_pct and uncertainty_high_pct that comes from the plant's output. Null: nothing is shared.
    ADD COLUMN output_low_pct   double precision CHECK (output_low_pct >= 0),
    ADD COLUMN output_high_pct  double precision CHECK (output_high_pct >= 0),
    ADD CONSTRAINT output_range_is_a_plants CHECK (num_nonnulls(output_low_pct, output_high_pct) = 0 OR (
        num_nonnulls(output_low_pct, output_high_pct) = 2 AND point_source_id IS NOT NULL AND missing_reason IS NULL)),
    ADD CONSTRAINT output_range_is_part_of_the_range CHECK (output_low_pct <= uncertainty_low_pct AND output_high_pct <= uncertainty_high_pct);

CREATE OR REPLACE VIEW passport_values AS
WITH members AS (
    SELECT id AS unit_id, id AS member_id, false AS is_rollup FROM spatial_units WHERE unit_type <> 'region'
    UNION ALL
    SELECT parent_id, id, true FROM spatial_units WHERE unit_type = 'district'
), obs AS (
    SELECT m.unit_id, m.member_id, o.inventory_run_id, o.year, o.scope, o.gpc_sector, o.subsector, o.gas, o.data_tier, o.missing_reason, o.point_source_id,
           coalesce(o.output_low_pct, 0) / 100 AS out_low, coalesce(o.output_high_pct, 0) / 100 AS out_high,
           coalesce(o.mass_t * g.gwp100, o.emissions_tco2e) AS e,
           CASE WHEN o.scope = 'lulucf' THEN sqrt(o.uncertainty_low_pct ^ 2 + a.pct ^ 2)
                ELSE least(sqrt(o.uncertainty_low_pct ^ 2 + a.pct ^ 2), 100) END / 100 AS low,
           sqrt(o.uncertainty_high_pct ^ 2 + a.pct ^ 2) / 100 AS high
    FROM activity_observations o
    JOIN inventory_runs r ON r.id = o.inventory_run_id
    LEFT JOIN gwp_values g ON g.gwp_ar_version = r.gwp_ar_version AND g.gas = o.gas
    LEFT JOIN point_source_districts p USING (point_source_id)
    JOIN members m ON m.member_id = coalesce(o.spatial_unit_id, p.district_id)
    CROSS JOIN LATERAL (SELECT CASE WHEN m.is_rollup THEN 0 ELSE coalesce(o.allocation_uncertainty_pct, 0) END AS pct) a
), grouped AS (
    SELECT inventory_run_id, unit_id, year, scope, gpc_sector, subsector,
           sum(e) AS e, sum(abs(e) * sqrt(low ^ 2 - out_low ^ 2)) AS lo, sum(abs(e) * sqrt(high ^ 2 - out_high ^ 2)) AS hi
    FROM obs GROUP BY 1, 2, 3, 4, 5, 6
    UNION ALL
    SELECT inventory_run_id, unit_id, year, scope, NULL, NULL, 0, sum(abs(e) * out_low), sum(abs(e) * out_high)
    FROM obs WHERE out_low > 0 OR out_high > 0 GROUP BY 1, 2, 3, 4, point_source_id
), totals AS (
    SELECT inventory_run_id, unit_id, year,
           sum(e) FILTER (WHERE scope = 'scope_1') AS s1,
           sum(e) FILTER (WHERE scope = 'scope_2') AS s2,
           sum(e) FILTER (WHERE scope = 'lulucf') AS lu,
           sqrt(sum(lo * lo) FILTER (WHERE scope = 'scope_1')) AS s1_lo, sqrt(sum(hi * hi) FILTER (WHERE scope = 'scope_1')) AS s1_hi,
           sqrt(sum(lo * lo) FILTER (WHERE scope = 'scope_2')) AS s2_lo, sqrt(sum(hi * hi) FILTER (WHERE scope = 'scope_2')) AS s2_hi,
           sqrt(sum(lo * lo) FILTER (WHERE scope = 'lulucf')) AS lu_lo, sqrt(sum(hi * hi) FILTER (WHERE scope = 'lulucf')) AS lu_hi
    FROM grouped GROUP BY 1, 2, 3
), tiers AS (
    SELECT inventory_run_id, unit_id, year,
           jsonb_object_agg(data_tier, round((100 * t / nullif(total, 0))::numeric, 1)) AS tier_breakdown_json
    FROM (
        SELECT inventory_run_id, unit_id, year, data_tier, sum(abs(e)) AS t,
               sum(sum(abs(e))) OVER (PARTITION BY inventory_run_id, unit_id, year) AS total
        FROM obs WHERE e IS NOT NULL GROUP BY 1, 2, 3, 4
    ) x GROUP BY 1, 2, 3
), exclusions AS (
    SELECT inventory_run_id, unit_id, year,
           jsonb_agg(jsonb_build_object('districts', codes, 'scope', scope, 'sector', gpc_sector, 'subsector', subsector,
                                        'gas', gas, 'reason', missing_reason) ORDER BY scope, gpc_sector, subsector, gas) AS items
    FROM (
        SELECT inventory_run_id, unit_id, year, scope, gpc_sector, subsector, gas, missing_reason,
               jsonb_agg(DISTINCT d.code) AS codes
        FROM obs JOIN spatial_units d ON d.id = member_id
        WHERE missing_reason IS NOT NULL GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
    ) y GROUP BY 1, 2, 3
)
SELECT t.inventory_run_id, t.unit_id AS spatial_unit_id, t.year,
       t.s1 AS gross_scope1_tco2e, t.s1 - t.s1_lo AS scope1_low_tco2e, t.s1 + t.s1_hi AS scope1_high_tco2e,
       t.s2 AS gross_scope2_tco2e, t.s2 - t.s2_lo AS scope2_low_tco2e, t.s2 + t.s2_hi AS scope2_high_tco2e,
       t.lu AS lulucf_net_flux_tco2e, t.lu - t.lu_lo AS lulucf_low_tco2e, t.lu + t.lu_hi AS lulucf_high_tco2e,
       t.s1 + t.lu AS net_territorial_tco2e,
       t.s1 + t.lu - sqrt(t.s1_lo ^ 2 + t.lu_lo ^ 2) AS uncertainty_low_tco2e,
       t.s1 + t.lu + sqrt(t.s1_hi ^ 2 + t.lu_hi ^ 2) AS uncertainty_high_tco2e,
       100 * greatest(-t.lu, 0) / nullif(t.s1, 0) AS removals_share_of_gross_pct,
       t.s1 / nullif(pop.value, 0) AS tco2e_per_capita,
       t.s1 / (coalesce(v.official_area_ha, v.area_ha) / 100) AS tco2e_per_km2,
       100 * c.green / nullif(c.green + coalesce(l.built_ha, 0) + coalesce(l.water_ha, 0) + coalesce(l.bare_ha, 0), 0) AS vegetation_cover_pct,
       l.biomass_stock_tc,
       coalesce(ti.tier_breakdown_json, '{}') AS tier_breakdown_json,
       coalesce(ex.items, '[]') || gaps.items AS exclusions_json
FROM totals t
JOIN inventory_runs r ON r.id = t.inventory_run_id
LEFT JOIN tiers ti USING (inventory_run_id, unit_id, year)
LEFT JOIN exclusions ex USING (inventory_run_id, unit_id, year)
LEFT JOIN unit_indicators pop ON pop.inventory_run_id = t.inventory_run_id AND pop.spatial_unit_id = t.unit_id
    AND pop.year = t.year AND pop.indicator = 'population'
LEFT JOIN land_cover_metrics l ON l.inventory_run_id = t.inventory_run_id AND l.spatial_unit_id = t.unit_id AND l.year = t.year
LEFT JOIN spatial_unit_versions v ON v.spatial_unit_id = t.unit_id AND v.boundary_set = r.boundary_set
    AND daterange(v.valid_from, v.valid_to) @> make_date(t.year, 12, 31)
CROSS JOIN LATERAL (
    -- Classes a source does not separate are null and count as nothing, but a year without any map stays null.
    SELECT CASE WHEN num_nonnulls(l.tree_ha, l.shrub_ha, l.grass_ha, l.crop_ha, l.wetland_ha) > 0 THEN
           coalesce(l.tree_ha, 0) + coalesce(l.shrub_ha, 0) + coalesce(l.grass_ha, 0) + coalesce(l.crop_ha, 0) + coalesce(l.wetland_ha, 0) END AS green
) c
CROSS JOIN LATERAL (
    SELECT coalesce(jsonb_agg(jsonb_build_object('districts', jsonb_build_array(d.code), 'reason', 'no data for this district in this run')
                              ORDER BY d.code), '[]') AS items
    FROM spatial_units d
    WHERE d.parent_id = t.unit_id AND d.unit_type = 'district'
      AND NOT EXISTS (SELECT FROM totals x WHERE x.unit_id = d.id AND x.inventory_run_id = t.inventory_run_id AND x.year = t.year)
) gaps;
