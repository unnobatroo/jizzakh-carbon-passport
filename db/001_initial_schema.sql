-- Jizzakh carbon passport: initial schema.
-- Follows CLAUDE.md section 6 with the changes approved in discovery/03-architecture-and-plan.md.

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
    parent_id  bigint REFERENCES spatial_units,
    UNIQUE (unit_type, code),
    CHECK (unit_type <> 'district' OR parent_id IS NOT NULL)
);

-- Boundaries change (Zomin and Zarbdor, about 2017) and boundary sets disagree.
CREATE TABLE spatial_unit_versions (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    spatial_unit_id   bigint NOT NULL REFERENCES spatial_units,
    boundary_set      text NOT NULL,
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

CREATE TABLE point_sources (
    id                     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name                   text NOT NULL UNIQUE,
    sector                 text NOT NULL,
    subsector              text NOT NULL,
    reporting_district_id  bigint NOT NULL REFERENCES spatial_units,
    assignment_basis       text NOT NULL CHECK (assignment_basis IN ('registered_address', 'map_position', 'partner_confirmed')),
    h3_res8_code           text,
    geom                   geometry(Point, 4326) NOT NULL,
    commissioning_year     int,  -- null means unknown, and then nothing may be backcast
    decommissioning_year   int,
    capacity_timeline      jsonb NOT NULL DEFAULT '{}',  -- {"first year": tonnes a year}
    external_ids           jsonb NOT NULL DEFAULT '{}',
    source_ref             text NOT NULL,
    CHECK (decommissioning_year >= commissioning_year)
);
CREATE INDEX ON point_sources USING gist (geom);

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
    uncertainty_pct         double precision CHECK (uncertainty_pct >= 0),  -- null when the source states none
    is_placeholder_default  boolean NOT NULL,
    source_ref              text NOT NULL,
    notes                   text,
    valid_from              int NOT NULL,
    valid_to                int CHECK (valid_to >= valid_from),
    version                 int NOT NULL DEFAULT 1,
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
    mass_t              double precision,  -- tonnes of the gas itself
    emissions_tco2e     double precision,  -- filled by the database from mass_t and the run's warming potentials
    missing_reason      text,
    data_tier           int NOT NULL CHECK (data_tier IN (1, 2, 3)),
    series_method       text NOT NULL CHECK (series_method IN ('measured', 'spliced_overlap', 'spliced_surrogate', 'uncalibrated_proxy')),
    allocation_method   text,  -- set when a regional total was shared out
    is_series_break     boolean NOT NULL DEFAULT false,
    uncertainty_pct     double precision CHECK (uncertainty_pct >= 0),  -- half-width of the 95% range
    emission_factor_id  bigint REFERENCES emission_factors,
    snapshot_id         bigint REFERENCES source_snapshots,
    source_ref          text NOT NULL,
    CONSTRAINT area_or_point CHECK (num_nonnulls(spatial_unit_id, point_source_id) = 1),
    CONSTRAINT missing_is_not_zero CHECK ((mass_t IS NULL) = (missing_reason IS NOT NULL)),
    CONSTRAINT value_has_uncertainty CHECK (mass_t IS NULL OR uncertainty_pct IS NOT NULL),
    CONSTRAINT only_land_use_removes CHECK (scope = 'lulucf' OR mass_t >= 0),
    CONSTRAINT land_use_is_afolu CHECK (scope <> 'lulucf' OR gpc_sector = 'afolu'),
    CONSTRAINT cropland_is_neutral CHECK (NOT (scope = 'lulucf' AND subsector = 'annual_cropland' AND gas = 'CO2' AND mass_t <> 0)),
    UNIQUE NULLS NOT DISTINCT (inventory_run_id, spatial_unit_id, point_source_id, year, month, gpc_sector, subsector, scope, gas)
);

CREATE TABLE unit_indicators (
    inventory_run_id  bigint NOT NULL REFERENCES inventory_runs,
    spatial_unit_id   bigint NOT NULL REFERENCES spatial_units,
    year              int NOT NULL,
    indicator         text NOT NULL,  -- 'population', 'cattle_head', ...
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
-- Uncertainty: linear within a subsector (districts share one regional total, gases one activity),
-- root sum of squares between subsectors.
CREATE VIEW passport_values AS
WITH members AS (
    SELECT id AS unit_id, id AS member_id FROM spatial_units WHERE unit_type <> 'region'
    UNION ALL
    SELECT parent_id, id FROM spatial_units WHERE unit_type = 'district'
), obs AS (
    SELECT m.unit_id, o.*
    FROM activity_observations o
    LEFT JOIN point_sources p ON p.id = o.point_source_id
    JOIN members m ON m.member_id = coalesce(o.spatial_unit_id, p.reporting_district_id)
), grouped AS (
    SELECT inventory_run_id, unit_id, year, scope, gpc_sector, subsector,
           sum(emissions_tco2e) AS e, sum(abs(emissions_tco2e) * uncertainty_pct / 100) AS u
    FROM obs GROUP BY 1, 2, 3, 4, 5, 6
), totals AS (
    SELECT inventory_run_id, unit_id, year,
           sum(e) FILTER (WHERE scope = 'scope_1') AS s1,
           sum(e) FILTER (WHERE scope = 'scope_2') AS s2,
           sum(e) FILTER (WHERE scope = 'lulucf') AS lu,
           sqrt(sum(u * u) FILTER (WHERE scope = 'scope_1')) AS s1_u,
           sqrt(sum(u * u) FILTER (WHERE scope = 'scope_2')) AS s2_u,
           sqrt(sum(u * u) FILTER (WHERE scope = 'lulucf')) AS lu_u
    FROM grouped GROUP BY 1, 2, 3
), tiers AS (
    SELECT inventory_run_id, unit_id, year,
           jsonb_object_agg(data_tier, round((100 * t / nullif(total, 0))::numeric, 1)) AS tier_breakdown_json
    FROM (
        SELECT inventory_run_id, unit_id, year, data_tier, sum(abs(emissions_tco2e)) AS t,
               sum(sum(abs(emissions_tco2e))) OVER (PARTITION BY inventory_run_id, unit_id, year) AS total
        FROM obs WHERE emissions_tco2e IS NOT NULL GROUP BY 1, 2, 3, 4
    ) x GROUP BY 1, 2, 3
)
SELECT t.inventory_run_id, t.unit_id AS spatial_unit_id, t.year,
       t.s1 AS gross_scope1_tco2e, t.s1_u AS scope1_uncertainty_tco2e,
       t.s2 AS gross_scope2_tco2e, t.s2_u AS scope2_uncertainty_tco2e,
       t.lu AS lulucf_net_flux_tco2e, t.lu_u AS lulucf_uncertainty_tco2e,
       t.s1 + t.lu AS net_territorial_tco2e,
       t.s1 + t.lu - sqrt(t.s1_u ^ 2 + t.lu_u ^ 2) AS uncertainty_low_tco2e,
       t.s1 + t.lu + sqrt(t.s1_u ^ 2 + t.lu_u ^ 2) AS uncertainty_high_tco2e,
       100 * greatest(-t.lu, 0) / nullif(t.s1, 0) AS removals_share_of_gross_pct,
       t.s1 / nullif(pop.value, 0) AS tco2e_per_capita,
       t.s1 / (coalesce(v.official_area_ha, v.area_ha) / 100) AS tco2e_per_km2,
       100 * (l.tree_ha + l.shrub_ha + l.grass_ha + l.crop_ha)
           / nullif(l.tree_ha + l.shrub_ha + l.grass_ha + l.crop_ha + l.built_ha + l.water_ha + l.bare_ha, 0) AS vegetation_cover_pct,
       l.biomass_stock_tc,
       coalesce(ti.tier_breakdown_json, '{}') AS tier_breakdown_json,
       ex.exclusions_json
FROM totals t
JOIN inventory_runs r ON r.id = t.inventory_run_id
LEFT JOIN tiers ti USING (inventory_run_id, unit_id, year)
LEFT JOIN unit_indicators pop ON pop.inventory_run_id = t.inventory_run_id AND pop.spatial_unit_id = t.unit_id
    AND pop.year = t.year AND pop.indicator = 'population'
LEFT JOIN land_cover_metrics l ON l.inventory_run_id = t.inventory_run_id AND l.spatial_unit_id = t.unit_id AND l.year = t.year
LEFT JOIN spatial_unit_versions v ON v.spatial_unit_id = t.unit_id AND v.boundary_set = r.boundary_set
    AND daterange(v.valid_from, v.valid_to) @> make_date(t.year, 12, 31)
CROSS JOIN LATERAL (
    SELECT coalesce(jsonb_agg(e ORDER BY e::text), '[]') AS exclusions_json
    FROM (
        SELECT DISTINCT jsonb_build_object('district', d.code, 'scope', o.scope, 'sector', o.gpc_sector,
                                           'subsector', o.subsector, 'gas', o.gas, 'reason', o.missing_reason) AS e
        FROM obs o
        LEFT JOIN point_sources p ON p.id = o.point_source_id
        JOIN spatial_units d ON d.id = coalesce(o.spatial_unit_id, p.reporting_district_id)
        WHERE o.missing_reason IS NOT NULL
          AND (o.inventory_run_id, o.unit_id, o.year) = (t.inventory_run_id, t.unit_id, t.year)
        UNION ALL
        SELECT jsonb_build_object('district', d.code, 'reason', 'no data for this district in this run')
        FROM spatial_units d
        WHERE d.parent_id = t.unit_id AND d.unit_type = 'district'
          AND NOT EXISTS (SELECT FROM totals x WHERE x.unit_id = d.id
                          AND x.inventory_run_id = t.inventory_run_id AND x.year = t.year)
    ) y
) ex;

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
    gwp double precision;
    plant point_sources;
BEGIN
    SELECT g.gwp100 INTO gwp FROM inventory_runs r JOIN gwp_values g USING (gwp_ar_version)
    WHERE r.id = NEW.inventory_run_id AND g.gas = NEW.gas;
    IF gwp IS NULL THEN
        RAISE EXCEPTION 'no warming potential for gas %', NEW.gas;
    END IF;
    NEW.emissions_tco2e := NEW.mass_t * gwp;

    IF NEW.point_source_id IS NOT NULL AND NEW.mass_t <> 0 THEN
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
