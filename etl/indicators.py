"""What a run stores about each area besides emissions."""

from etl import greenness, land_cover, siat
from etl.shares import YEARS


def write(conn, run_id, t, people, snap, woods, stock, ids) -> None:
    """Kept beside the emissions, never part of them: people, land cover, greenness and the carbon stock in trees."""
    unit = dict(conn.execute("SELECT code, id FROM spatial_units").fetchall())
    population = people | {siat.REGION: t["population"].region}
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO unit_indicators VALUES (%s, %s, %s, 'population', 'people', %s, NULL, %s, %s)", [
            [run_id, unit[c], y, s[y] * 1000, snap["population"], "SIAT 246, 1 January; Zomin and Zarbdor before 2018 on today's boundaries"]
            for c, s in population.items() for y in YEARS])
        cover, ndvi = land_cover.cover(), greenness.load()
        for year in greenness.YEARS:  # the region is the average of its districts, weighted by area
            seen = [v for (_, y), v in ndvi.items() if y == year]
            ndvi[siat.REGION, year] = (sum(n * ha for n, ha in seen) / sum(ha for _, ha in seen), sum(ha for _, ha in seen))
        rows = []
        for (code, year), ha in cover.items():
            loss = woods[code][f"loss_{year}"]
            rows.append((code, year, ha | {"loss": loss, "stock": land_cover.standing(woods[code], year + 1) * stock}))
        for year in sorted({y for _, y in cover}):
            parts = [r for _, y, r in rows if y == year]
            rows.append((siat.REGION, year, {k: sum(p[k] for p in parts) for k in parts[0]}))
        cur.executemany(
            "INSERT INTO land_cover_metrics (inventory_run_id, spatial_unit_id, year, tree_ha, grass_ha, wetland_ha, crop_ha, built_ha, "
            "water_ha, bare_ha, ndvi_p90, tree_to_non_tree_loss_ha, loss_evidence, biomass_stock_tc, snapshot_id, source_ref) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'hansen', %s, %s, %s)",
            [[run_id, unit[c], y, h["tree"], h["grass"], h["wetland"], h["crop"], h["built"], h["water"], h["bare"],
              ndvi.get((c, y), (None,))[0], h["loss"], h["stock"], ids[land_cover.COVER_FILE],
              ("Esri yearly map; rangeland is stored as grass and includes shrubs. Loss: Hansen. "
              "Stock: forest standing at the end of the year x juniper stock, trees outside the mask not counted. "
              f"ndvi_p90, from 2019: {greenness.SOURCE}")] for c, y, h in rows])
