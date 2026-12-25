# Jizzakh carbon passport

Open greenhouse gas inventory for the 13 districts of Jizzakh Region, Uzbekistan, built with the National Center for Climate Change in Tashkent.

**Status:** a first, unpublished inventory exists for all 13 districts, 2015–2025, with an API to read it. The map is phase 3 of the [plan](discovery/03-architecture-and-plan.md). Every figure is a draft: see `exclusions` in each answer for what is missing.

| Read | For |
|---|---|
| [discovery/01-data-audit.md](discovery/01-data-audit.md) | What each source returned for Jizzakh |
| [discovery/02-source-contradictions.md](discovery/02-source-contradictions.md) | Where the sources disagree, and which one we use |
| [discovery/03-architecture-and-plan.md](discovery/03-architecture-and-plan.md) | Methods, schema, map concept, phases |
| [db/001_initial_schema.sql](db/001_initial_schema.sql) | Tables, passport totals, and the rules the database enforces |
| [db/seeds/emission_factors.csv](db/seeds/emission_factors.csv) | Every factor, its source, and whether it is a placeholder |
| [etl/calc_engine.py](etl/calc_engine.py) | Splicing, backcasting, plants, allocation, land use |
| [etl/run.py](etl/run.py) | How every sector is estimated, shared between districts, or listed as missing |
| [data/snapshots/](data/snapshots/) | The exact source files behind the run, with dates and checksums |
| [discovery/results/](discovery/results/) | Script output and the district name table |

`CLAUDE.md` is the project specification. The approved changes are listed at its top.

## Run it

```sh
docker compose up -d                              # PostgreSQL 16 with PostGIS, port 5433
uv run alembic -c db/alembic.ini upgrade head     # create the tables
uv run python -m etl.run                          # one unpublished run from the stored source files, and a check table
uv run uvicorn api.main:app                       # the API, with interactive docs at localhost:8000/docs
uv run pytest                                     # uses its own temporary database
uv run discovery/sanity_check.py --odiac          # Zafarobod against Zomin, live data, about a minute
```

`etl.run --refresh` downloads every source again first. Set `DATABASE_URL` to use another server.

Google Earth Engine is optional, and only the check below uses it. Sign in once, put `GEE_PROJECT_ID=your-project-id` in `.env`, then:

```sh
uv run --group gee earthengine authenticate --auth_mode=localhost
uv run --env-file .env --group gee python -m discovery.gee_check    # about nine minutes
```

`GET /api/v1/passports/1708225?year=2025&run=latest` gives a passport and `/api/v1/passports/1708225/timeseries` all its years. `1708` is the region.

## Rules the database enforces

- A row belongs to an area or to a plant, never both, and a year is annual or monthly, never both.
- A region is the sum of its districts. Region-level rows are control totals and never enter a passport.
- A plant emits nothing outside its working life. Annual cropland has no net CO2 flux.
- A missing value is null with a reason, never zero.
- Observations, factors and published runs cannot be edited or deleted. Publishing a run freezes its passports.

A better emission factor is a new row in the CSV with a higher `version`; nothing in the code changes.
