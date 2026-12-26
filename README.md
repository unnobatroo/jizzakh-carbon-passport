# Jizzakh carbon passport

Open greenhouse gas inventory for the 13 districts of Jizzakh Region, Uzbekistan, built with the National Center for Climate Change in Tashkent.

**Status:** a first, unpublished inventory exists for all 13 districts, 2015–2025, with an API and a map to read it. Every figure is a draft: see `exclusions` in each answer for what is missing.

| Read | For |
|---|---|
| [discovery/01-data-audit.md](discovery/01-data-audit.md) | What each source returned for Jizzakh |
| [discovery/02-source-contradictions.md](discovery/02-source-contradictions.md) | Where the sources disagree, and which one we use |
| [discovery/03-architecture-and-plan.md](discovery/03-architecture-and-plan.md) | Methods, schema, map concept, phases |
| [db/001_initial_schema.sql](db/001_initial_schema.sql) | Tables, passport totals, and the rules the database enforces |
| [db/seeds/emission_factors.csv](db/seeds/emission_factors.csv) | Every factor, its source, and whether it is a placeholder |
| [etl/calc_engine.py](etl/calc_engine.py) | Splicing, backcasting, plants, allocation, land use |
| [etl/run.py](etl/run.py) | How every sector is estimated, shared between districts, or listed as missing |
| [PRODUCT.md](PRODUCT.md) | Who the map is for, and the rules it follows |
| [data/snapshots/](data/snapshots/) | The exact source files behind the run, with dates and checksums |
| [discovery/results/](discovery/results/) | Script output and the district name table |

`CLAUDE.md` is the project specification. The approved changes are listed at its top.

## Check the numbers yourself

There are four ways, from the quickest to the most thorough:

1. **On the page.** Open any row to see every number that goes into it, each with its source.
2. **In the browser.** The page's recalculation button opens [notebook/passport.py](notebook/passport.py), a [marimo](https://marimo.io) notebook: change any number of a passport and see what moves. After a change to it, run `sh notebook/export.sh`.
3. **In Excel.** The page's download button, `GET /api/v1/workbook.xlsx` or `uv run python -m etl.workbook out.xlsx` gives the whole calculation as live formulas, in Russian or English (`?lang=en`, or `en` after the file name), with a sheet of the general formulas: every district, year and gas, the shares, the factors, the sources, and a column that compares each total with the passport.
4. **From the source files.** `docker compose up` rebuilds the run from [data/snapshots/](data/snapshots/). Each file is checked against its SHA-256 first, and `etl.run --refresh` downloads them again.

The steps are written twice on purpose. [etl/run.py](etl/run.py) makes the run, [etl/workings.py](etl/workings.py) explains it, and `tests/test_workings.py` checks that both give the same tonnes for every row.

## Run it

```sh
docker compose up                                 # everything: the map is at localhost:8000, API docs at /docs
```

To work on it, run the parts yourself:

```sh
docker compose up -d db                           # PostgreSQL 16 with PostGIS, port 5433
uv run alembic -c db/alembic.ini upgrade head     # create the tables
uv run python -m etl.run                          # one unpublished run from the stored source files, and a check table
uv run uvicorn api.main:app                       # the API, with interactive docs at localhost:8000/docs
npm --prefix web install && npm --prefix web run dev    # the map with live reload, over the API above
uv run pytest                                     # uses its own temporary database
uv run discovery/sanity_check.py --odiac          # Zafarobod against Zomin, live data, about a minute
```

`uv run --group satellite python -m etl.run --refresh` downloads every source again first. Set `DATABASE_URL` to use another server.

Roads, towns, lakes and parks on the map load from OpenFreeMap (OpenStreetMap data), and the map works without them. The satellite tiles are stored in `web/public/tiles/`. `uv run --group satellite python -m etl.satellite_tiles` rebuilds them from open Sentinel-2 scenes at about 15 m a pixel. It needs about 5 GB of memory and up to half an hour. The land cover and forest layers are in `web/public/ground/`, and `uv run --group satellite python -m etl.ground_tiles` redraws them.

The interface is in Russian and English (`web/src/lang.ts` picks one from `?lang=`, the last choice or the system). Its words live beside each other in the components and in `web/src/words.ts`, `web/src/parts.ts` and `web/src/names.{ru,en}.json`, which the workbook shares, and its source list in `web/src/sources.ts`.

`vercel.json` puts the page and the API on Vercel as two services, over any PostgreSQL with PostGIS. The API reads through `DATABASE_URL`, which should be an account that can only read. To load a new run, set `OWNER_DATABASE_URL` for one build; without it the build leaves the database alone.

Google Earth Engine is optional. The peak greenness it gives is stored in `data/snapshots/ndvi_p90.csv`, so runs never call it. To rebuild that table, sign in once, put `GEE_PROJECT_ID=your-project-id` in `.env`, then:

```sh
uv run --group gee earthengine authenticate --auth_mode=localhost
uv run --env-file .env --group gee python -m etl.greenness          # ndvi_p90 for every district, 2019 to 2025
uv run --env-file .env --group gee python -m discovery.gee_check    # Dynamic World check over Zomin, about nine minutes
```

`GET /api/v1/passports/1708225?year=2025&run=latest` gives a passport and `/api/v1/passports/1708225/timeseries` all its years. `1708` is the region. `/api/v1/passports` holds every area and year, `/api/v1/point-sources` the plants and `/api/v1/layers/geojson` the outlines.

## Licences

Code: [Apache 2.0](LICENSE). The project's own data and texts: [CC BY 4.0](DATA-LICENSE). Every source keeps its own licence, listed there and in [data/snapshots/index.json](data/snapshots/index.json).

## Rules the database enforces

- A row belongs to an area or to a plant, never both, and a year is annual or monthly, never both.
- A region is the sum of its districts. Region-level rows are control totals and never enter a passport.
- A plant emits nothing outside its working life. Annual cropland has no net CO2 flux.
- A missing value is null with a reason, never zero.
- Observations, factors and published runs cannot be edited or deleted. Publishing a run freezes its passports.

A better emission factor is a new row in the CSV with a higher `version`; nothing in the code changes.
