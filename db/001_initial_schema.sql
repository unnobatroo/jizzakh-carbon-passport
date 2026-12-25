-- Jizzakh carbon passport: initial schema.
-- Follows CLAUDE.md section 6 with the changes approved in discovery/03-architecture-and-plan.md.
--
-- Uncertainty is stored as two half-widths of the 95% range, in percent of the absolute value:
-- low = |v| * low_pct / 100 below, high = |v| * high_pct / 100 above. A quantity that cannot be negative
-- has low_pct <= 100, so its lower bound never drops below zero.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- ---------------------------------------------------------------- sources and places

-- Sources rewrite their own history, so every number points at one dated copy.
CREATE TABLE source_snapshots (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_key    text NOT NULL,
    url           text NOT NULL,
    retrieved_at  timestamptz NOT NULL,
    sha256        text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    licence       text,
    storage_path  text NOT NULL,
    UNIQUE (source_key, sha256)
);

CREATE TABLE spatial_units (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    unit_type  text NOT NULL CHECK (unit_type IN ('region', 'district', 'h3_res7', 'h3_res8', 'mahalla')),
    code       text NOT NULL,
    name_en    text,
    name_uz    text,
    name_ru    text,
    parent_id  bigint REFERENCES spatial_units,
    UNIQUE (unit_type, code),
    CHECK (unit_type <> 'district' OR parent_id IS NOT NULL)
);

-- The names and codes other sources use for our units.
CREATE TABLE admin_crosswalk (
    spatial_unit_id  bigint NOT NULL REFERENCES spatial_units,
    scheme           text NOT NULL,  -- 'hdx_pcode', 'gadm', ...
    external_id      text NOT NULL,
    note             text,
    PRIMARY KEY (spatial_unit_id, scheme)
);

-- Boundaries change (Zomin and Zarbdor, about 2017) and boundary sets disagree.
CREATE TABLE spatial_unit_versions (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    spatial_unit_id   bigint NOT NULL REFERENCES spatial_units,
    boundary_set      text NOT NULL,
    is_cadastral      boolean NOT NULL DEFAULT false,  -- official cadastre polygon: decides which district a stack is in
    valid_from        date NOT NULL,
    valid_to          date,
    geom              geometry(MultiPolygon, 4326) NOT NULL,
    area_ha           double precision GENERATED ALWAYS AS (ST_Area(geom::geography) / 10000) STORED,
    official_area_ha  double precision CHECK (official_area_ha > 0),
    snapshot_id       bigint REFERENCES source_snapshots,
    CHECK (valid_to > valid_from),
    EXCLUDE USING gist (spatial_unit_id WITH =, boundary_set WITH =, daterange(valid_from, valid_to) WITH &&)
);
CREATE INDEX ON spatial_unit_versions USING gist (geom);

-- One hexagon cut by one district. Fragments add up exactly to districts; whole hexagons do not.
CREATE TABLE spatial_fragments (
    id                   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    h3_unit_id           bigint NOT NULL REFERENCES spatial_units,
    district_version_id  bigint NOT NULL REFERENCES spatial_unit_versions,
    geom                 geometry(MultiPolygon, 4326) NOT NULL,
    area_ha              double precision GENERATED ALWAYS AS (ST_Area(geom::geography) / 10000) STORED,
    UNIQUE (h3_unit_id, district_version_id)
);
CREATE INDEX ON spatial_fragments USING gist (geom);

-- Where a plant stands and where its owner is registered are separate facts. Emissions follow the stack.
-- The legal and physical fields match the application form in Annex 2 of Cabinet of Ministers Resolution 234 (2026):
-- section I (applicant), section II (facility), section V (coordinates).
CREATE TABLE point_sources (
    id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name                   text NOT NULL UNIQUE,
    sector                 text NOT NULL,
    subsector              text NOT NULL,
    geom                   geometry(Point, 4326) NOT NULL,  -- the stack
    h3_res8_code           text,
    -- The facility's physical district. Used only until a cadastre polygon contains the stack: see point_source_districts.
    reporting_district_id  bigint NOT NULL REFERENCES spatial_units,
    assignment_basis       text NOT NULL CHECK (assignment_basis IN ('map_position', 'site_address', 'partner_confirmed')),
    legal_name             text,
    stir                   text CHECK (stir ~ '^[0-9]{9}$'),  -- taxpayer number
    ifut                   text,                              -- economic activity code
    legal_district_id      bigint REFERENCES spatial_units,   -- registered address: never used for emissions
    eia_category           int CHECK (eia_category IN (1, 2, 3)),  -- Resolution 234, Annex 1
    commissioning_year     int,  -- null means unknown, and then nothing may be backcast
    decommissioning_year   int,
    capacity_timeline      jsonb NOT NULL DEFAULT '{}',  -- {"first year": tonnes a year}
    external_ids           jsonb NOT NULL DEFAULT '{}',
    source_ref             text NOT NULL,
    CHECK (decommissioning_year >= commissioning_year)
);
CREATE INDEX ON point_sources USING gist (geom);

CREATE VIEW point_source_districts AS
SELECT p.id AS point_source_id, coalesce(c.spatial_unit_id, p.reporting_district_id) AS district_id,
       CASE WHEN c.spatial_unit_id IS NULL THEN p.assignment_basis ELSE 'cadastre' END AS basis
FROM point_sources p
LEFT JOIN LATERAL (
    SELECT v.spatial_unit_id
    FROM spatial_unit_versions v JOIN spatial_units u ON u.id = v.spatial_unit_id
    WHERE u.unit_type = 'district' AND v.is_cadastral AND v.valid_to IS NULL AND ST_Covers(v.geom, p.geom)
    ORDER BY v.valid_from DESC, v.spatial_unit_id LIMIT 1
) c ON true;

-- ---------------------------------------------------------------- factors

CREATE TABLE gwp_values (
    gwp_ar_version  text NOT NULL CHECK (gwp_ar_version IN ('AR5', 'AR6')),
    gas             text NOT NULL CHECK (gas IN ('CO2', 'CH4', 'CH4_fossil', 'N2O')),
    gwp100          double precision NOT NULL CHECK (gwp100 > 0),
    source_ref      text NOT NULL,
    PRIMARY KEY (gwp_ar_version, gas)
);

-- Rows never change. A better value is a new row with a higher version.
CREATE TABLE emission_factors (
    id                      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sector                  text NOT NULL,
    activity_type           text NOT NULL,
    gas                     text CHECK (gas IN ('CO2', 'CH4', 'CH4_fossil', 'N2O')),  -- null for heat content, biomass and similar
    value                   double precision NOT NULL,
    unit                    text NOT NULL,
    uncertainty_low_pct     double precision CHECK (uncertainty_low_pct BETWEEN 0 AND 100),  -- both null when the source states none
    uncertainty_high_pct    double precision CHECK (uncertainty_high_pct >= 0),
    is_placeholder_default  boolean NOT NULL,
    source_ref              text NOT NULL,
    notes                   text,
    valid_from              int NOT NULL,
    valid_to                int CHECK (valid_to >= valid_from),
    version                 int NOT NULL DEFAULT 1,
    CHECK ((uncertainty_low_pct IS NULL) = (uncertainty_high_pct IS NULL)),
    UNIQUE NULLS NOT DISTINCT (activity_type, gas, valid_from, version)
);

-- ---------------------------------------------------------------- inventory

CREATE TABLE inventory_runs (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    version_tag        text NOT NULL UNIQUE,
    created_at         timestamptz NOT NULL DEFAULT now(),
    gwp_ar_version     text NOT NULL DEFAULT 'AR5' CHECK (gwp_ar_version IN ('AR5', 'AR6')),
    boundary_set       text NOT NULL,
    methodology_notes  text NOT NULL,
    is_published       boolean NOT NULL DEFAULT false
);

CREATE TABLE activity_observations (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_run_id    bigint NOT NULL REFERENCES inventory_runs,
    spatial_unit_id     bigint REFERENCES spatial_units,
    point_source_id     bigint REFERENCES point_sources,
    year                int NOT NULL,
    month               int CHECK (month BETWEEN 1 AND 12),
    gpc_sector          text NOT NULL CHECK (gpc_sector IN ('stationary_energy', 'transportation', 'waste', 'ippu', 'afolu')),
    subsector           text NOT NULL,
    scope               text NOT NULL CHECK (scope IN ('scope_1', 'scope_2', 'lulucf')),
    gas                 text NOT NULL,
    activity_value      double precision,
    activity_unit       text,
    mass_t              double precision,  -- tonnes of the gas itself; passports convert it with the run's warming potentials
    emissions_tco2e     double precision,  -- only for sources that publish CO2e and no gas masses (gas = 'CO2e')
    co2e_gwp_ar_version text CHECK (co2e_gwp_ar_version IN ('AR5', 'AR6')),  -- the potentials behind emissions_tco2e
    missing_reason      text,
    data_tier           int NOT NULL CHECK (data_tier IN (1, 2, 3)),
    series_method       text NOT NULL CHECK (series_method IN ('measured', 'spliced_overlap', 'spliced_surrogate', 'uncalibrated_proxy')),
    allocation_method   text,  -- set when a regional total was shared out
    is_series_break     boolean NOT NULL DEFAULT false,
    uncertainty_low_pct   double precision CHECK (uncertainty_low_pct >= 0),
    uncertainty_high_pct  double precision CHECK (uncertainty_high_pct >= 0),
    -- Extra error from sharing out a regional total. It cancels in the region, so only districts carry it.
    allocation_uncertainty_pct  double precision CHECK (allocation_uncertainty_pct >= 0),
    emission_factor_id  bigint REFERENCES emission_factors,
    snapshot_id         bigint REFERENCES source_snapshots,
    source_ref          text NOT NULL,
    CONSTRAINT area_or_point CHECK (num_nonnulls(spatial_unit_id, point_source_id) = 1),
    CONSTRAINT one_value_or_a_reason CHECK (num_nonnulls(mass_t, emissions_tco2e, missing_reason) = 1),
    CONSTRAINT co2e_only_without_mass CHECK ((emissions_tco2e IS NOT NULL) = (co2e_gwp_ar_version IS NOT NULL)
                                             AND (emissions_tco2e IS NULL OR gas = 'CO2e') AND (mass_t IS NULL OR gas <> 'CO2e')),
    CONSTRAINT value_has_uncertainty CHECK (missing_reason IS NOT NULL OR num_nonnulls(uncertainty_low_pct, uncertainty_high_pct) = 2),
    CONSTRAINT allocation_has_method CHECK (allocation_uncertainty_pct IS NULL OR allocation_method IS NOT NULL),
    CONSTRAINT only_land_use_removes CHECK (scope = 'lulucf' OR (coalesce(mass_t, emissions_tco2e, 0) >= 0
                                                                 AND coalesce(uncertainty_low_pct, 0) <= 100)),
    CONSTRAINT land_use_is_afolu CHECK (scope <> 'lulucf' OR gpc_sector = 'afolu'),
    CONSTRAINT cropland_is_neutral CHECK (NOT (scope = 'lulucf' AND subsector = 'annual_cropland' AND gas = 'CO2' AND mass_t <> 0)),
    UNIQUE NULLS NOT DISTINCT (inventory_run_id, spatial_unit_id, point_source_id, year, month, gpc_sector, subsector, scope, gas)
);

CREATE TABLE unit_indicators (
    inventory_run_id  bigint NOT NULL REFERENCES inventory_runs,
    spatial_unit_id   bigint NOT NULL REFERENCES spatial_units,
    year              int NOT NULL,
    indicator         text NOT NULL,  -- 'population', 'cattle', ...
    unit              text NOT NULL,
    value             double precision,
    missing_reason    text,
    snapshot_id       bigint REFERENCES source_snapshots,
    source_ref        text NOT NULL,
    PRIMARY KEY (inventory_run_id, spatial_unit_id, year, indicator),
    CHECK ((value IS NULL) = (missing_reason IS NOT NULL))
);

-- Areas and stocks only. The flux lives in activity_observations, so it has one home.
CREATE TABLE land_cover_metrics (
    id                        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_run_id          bigint NOT NULL REFERENCES inventory_runs,
    spatial_unit_id           bigint NOT NULL REFERENCES spatial_units,
    year                      int NOT NULL,
    tree_ha                   double precision,
    shrub_ha                  double precision,
    grass_ha                  double precision,
    wetland_ha                double precision,  -- flooded vegetation and reeds, as around Aydar-Arnasay
    crop_ha                   double precision,
    built_ha                  double precision,
    water_ha                  double precision,
    bare_ha                   double precision,
    ndvi_p90                  double precision,
    tree_to_non_tree_loss_ha  double precision,
    loss_evidence             text CHECK (loss_evidence IN ('hansen', 'field', 'cadastre', 'image_interpretation')),
    biomass_stock_tc          double precision,
    snapshot_id               bigint REFERENCES source_snapshots,
    source_ref                text NOT NULL,
    CONSTRAINT loss_needs_evidence CHECK (tree_to_non_tree_loss_ha IS NULL OR loss_evidence IS NOT NULL),
    UNIQUE (inventory_run_id, spatial_unit_id, year)
);

-- ---------------------------------------------------------------- passports

-- A district is its own area rows plus its point sources. A region is the sum of its districts,
-- so region-level rows act as control totals and never enter a passport.
-- Uncertainty is added in tonnes, never in percent: linearly within a subsector (districts share one regional total,
-- gases one activity), as a root sum of squares between subsectors and between Scope 1 and land use.
CREATE VIEW passport_values AS
WITH members AS (
    SELECT id AS unit_id, id AS member_id, false AS is_rollup FROM spatial_units WHERE unit_type <> 'region'
    UNION ALL
    SELECT parent_id, id, true FROM spatial_units WHERE unit_type = 'district'
), obs AS (
    SELECT m.unit_id, m.member_id, o.inventory_run_id, o.year, o.scope, o.gpc_sector, o.subsector, o.gas, o.data_tier, o.missing_reason,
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
           sum(e) AS e, sum(abs(e) * low) AS lo, sum(abs(e) * high) AS hi
    FROM obs GROUP BY 1, 2, 3, 4, 5, 6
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

-- Frozen copy, written when a run is published.
CREATE TABLE carbon_passports AS SELECT * FROM passport_values WITH NO DATA;
ALTER TABLE carbon_passports
    ADD PRIMARY KEY (inventory_run_id, spatial_unit_id, year),
    ADD FOREIGN KEY (inventory_run_id) REFERENCES inventory_runs,
    ADD FOREIGN KEY (spatial_unit_id) REFERENCES spatial_units;

-- ---------------------------------------------------------------- rules the database enforces

CREATE FUNCTION forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is append-only: add a new run or version instead', TG_TABLE_NAME;
END $$;

CREATE FUNCTION require_draft_run() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM FROM inventory_runs WHERE id = NEW.inventory_run_id AND NOT is_published FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'inventory run % is published or does not exist', NEW.inventory_run_id;
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION prepare_observation() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    run_ar text;
    plant point_sources;
BEGIN
    SELECT gwp_ar_version INTO run_ar FROM inventory_runs WHERE id = NEW.inventory_run_id;
    IF NEW.co2e_gwp_ar_version <> run_ar THEN
        RAISE EXCEPTION 'this CO2e uses % potentials but the run uses %: load the gases separately', NEW.co2e_gwp_ar_version, run_ar;
    END IF;
    IF NEW.gas <> 'CO2e' AND NEW.mass_t IS NOT NULL AND NOT EXISTS (SELECT FROM gwp_values WHERE gwp_ar_version = run_ar AND gas = NEW.gas) THEN
        RAISE EXCEPTION 'no warming potential for gas %', NEW.gas;
    END IF;

    IF NEW.point_source_id IS NOT NULL AND coalesce(NEW.mass_t, NEW.emissions_tco2e) <> 0 THEN
        SELECT * INTO plant FROM point_sources WHERE id = NEW.point_source_id;
        IF NEW.year < plant.commissioning_year OR NEW.year > plant.decommissioning_year THEN
            RAISE EXCEPTION '% was not operating in %, so its emissions must be 0', plant.name, NEW.year;
        END IF;
    END IF;

    -- A year is reported either as one annual row or as monthly rows; both would count twice.
    IF EXISTS (SELECT FROM activity_observations o
               WHERE o.inventory_run_id = NEW.inventory_run_id AND o.year = NEW.year AND o.scope = NEW.scope
                 AND o.gpc_sector = NEW.gpc_sector AND o.subsector = NEW.subsector AND o.gas = NEW.gas
                 AND o.spatial_unit_id IS NOT DISTINCT FROM NEW.spatial_unit_id
                 AND o.point_source_id IS NOT DISTINCT FROM NEW.point_source_id
                 AND (o.month IS NULL) <> (NEW.month IS NULL)) THEN
        RAISE EXCEPTION 'annual and monthly rows for the same source and year';
    END IF;
    -- The same goes for a CO2e total next to the gases it is made of.
    IF EXISTS (SELECT FROM activity_observations o
               WHERE o.inventory_run_id = NEW.inventory_run_id AND o.year = NEW.year AND o.scope = NEW.scope
                 AND o.gpc_sector = NEW.gpc_sector AND o.subsector = NEW.subsector
                 AND o.spatial_unit_id IS NOT DISTINCT FROM NEW.spatial_unit_id
                 AND o.point_source_id IS NOT DISTINCT FROM NEW.point_source_id
                 AND (o.gas = 'CO2e') <> (NEW.gas = 'CO2e')) THEN
        RAISE EXCEPTION 'a CO2e total and separate gases for the same source and year';
    END IF;
    RETURN NEW;
END $$;

CREATE FUNCTION publish_run() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.is_published OR to_jsonb(NEW) - 'is_published' <> to_jsonb(OLD) - 'is_published' THEN
        RAISE EXCEPTION 'a run can only change from draft to published';
    END IF;
    IF NEW.is_published THEN
        INSERT INTO carbon_passports SELECT * FROM passport_values WHERE inventory_run_id = NEW.id;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER publish BEFORE UPDATE ON inventory_runs FOR EACH ROW EXECUTE FUNCTION publish_run();
CREATE TRIGGER no_delete BEFORE DELETE OR TRUNCATE ON inventory_runs EXECUTE FUNCTION forbid_change();

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['source_snapshots', 'gwp_values', 'emission_factors', 'activity_observations',
                             'unit_indicators', 'land_cover_metrics', 'carbon_passports'] LOOP
        EXECUTE format('CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON %I EXECUTE FUNCTION forbid_change()', t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['activity_observations', 'unit_indicators', 'land_cover_metrics', 'carbon_passports'] LOOP
        EXECUTE format('CREATE TRIGGER a_draft_only BEFORE INSERT ON %I FOR EACH ROW EXECUTE FUNCTION require_draft_run()', t);
    END LOOP;
END $$;
CREATE TRIGGER prepare BEFORE INSERT ON activity_observations FOR EACH ROW EXECUTE FUNCTION prepare_observation();
