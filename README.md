# Jizzakh carbon passport

Open greenhouse gas inventory for the 13 districts of Jizzakh Region, Uzbekistan, built with the National Center for Climate Change in Tashkent.

**Status:** the database and the calculations work. No inventory has been produced yet; that is phase 2 of the [plan](discovery/03-architecture-and-plan.md).

| Read | For |
|---|---|
| [discovery/01-data-audit.md](discovery/01-data-audit.md) | What each source returned for Jizzakh |
| [discovery/02-source-contradictions.md](discovery/02-source-contradictions.md) | Where the sources disagree, and which one we use |
| [discovery/03-architecture-and-plan.md](discovery/03-architecture-and-plan.md) | Methods, schema, map concept, phases |
| [db/001_initial_schema.sql](db/001_initial_schema.sql) | Tables, passport totals, and the rules the database enforces |
| [db/seeds/emission_factors.csv](db/seeds/emission_factors.csv) | Every factor, its source, and whether it is a placeholder |
| [etl/calc_engine.py](etl/calc_engine.py) | Splicing, backcasting, plants, allocation, land use |
| [discovery/results/](discovery/results/) | Script output and the district name table |

`CLAUDE.md` is the project specification. The approved changes are listed at its top.

## Run it

```sh
docker compose up -d                              # PostgreSQL 16 with PostGIS, port 5433
uv run alembic -c db/alembic.ini upgrade head     # create the tables
uv run python -m etl.seed                         # load factors, districts and the two kilns
uv run pytest                                     # uses its own temporary database
uv run discovery/sanity_check.py --odiac          # Zafarobod against Zomin, live data, about a minute
```

Set `DATABASE_URL` to use another server.

## Rules the database enforces

- A row belongs to an area or to a plant, never both, and a year is annual or monthly, never both.
- A region is the sum of its districts. Region-level rows are control totals and never enter a passport.
- A plant emits nothing outside its working life. Annual cropland has no net CO2 flux.
- A missing value is null with a reason, never zero.
- Observations, factors and published runs cannot be edited or deleted. Publishing a run freezes its passports.

A better emission factor is a new row in the CSV with a higher `version`; nothing in the code changes.
