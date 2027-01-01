# Jizzakh carbon passport

Greenhouse gas emissions of Jizzakh Region, Uzbekistan, for each of its 13 districts and every year from 2015 to 2025. Each figure can be traced to its source.

**[Open the map](https://jizzakh-co2.vercel.app)**, in Russian or English.

The figures are a draft, not official statistics. Most are regional totals shared between districts. The page shows a range for each total and lists what is not counted.

## Why it exists

Under [Law No. O‘RQ-1073, Article 9](https://lex.uz/ru/docs/7618153), regional councils approve emissions programmes and monitor them. The national inventory has no split by region, and there is no archive by district. This project builds one from open data.

The method is designed to extend to other regions. The statistics already cover all 14, exact district borders do not yet.

## What changed on 26 December 2026

- A third cement plant, in Forish, was added: +497 kt in 2025.
- The grid factor now changes by year: 0.569 t CO₂ per MWh to 2023, 0.494 in 2024, 0.456 in 2025.
- The carbon stock of juniper forest went down from 71.4 to 20.7 t/ha.
- Cleared forest no longer counts as growing: 0.1 kt less uptake a year. No other figure moved.
- The ranges of soils, orchards, forest, electricity and cement were worked out again.
- Places without an estimate are shown on the map, with the reason.

## Check a figure

- **On the page:** open any row to see the numbers behind it, each with its source.
- **In the browser:** "Recalculate in the browser" lets you change the numbers and see the totals follow. The same calculation is also a [marimo](https://marimo.io) notebook: with the API running, `uvx marimo edit notebook/passport.py`.
- **In Excel:** the download holds the whole calculation as live formulas.
- **From the source files:** `docker compose up` rebuilds everything from [data/snapshots/](data/snapshots/).

## Run it

```sh
docker compose up
```

The map is then at [localhost:8000](http://localhost:8000) and the API docs at [localhost:8000/docs](http://localhost:8000/docs).

To work on the code you need [uv](https://docs.astral.sh/uv/), Node.js and Docker:

```sh
docker compose up -d db                               # PostgreSQL with PostGIS, port 5433
uv run alembic -c db/alembic.ini upgrade head         # create the tables
uv run python -m etl.run                              # calculate a run
uv run uvicorn api.main:app                           # start the API
npm --prefix web install && npm --prefix web run dev  # start the map with live reload
uv run pytest                                         # test, in a temporary database
uv run ruff check . && uv run ruff format .           # find mistakes, and lay the Python out the same way everywhere
npm --prefix web run format && npm --prefix web run check  # the same for the website, and check its types
```

Set `DATABASE_URL` to use another server.

## Where things are

| Folder | What is in it |
|---|---|
| [etl/](etl/) | The calculation. Start with [run.py](etl/run.py), then [sectors.py](etl/sectors.py) and [calc_engine.py](etl/calc_engine.py) |
| [db/](db/) | Tables, and every [emission factor](db/seeds/emission_factors.csv) with its source |
| [data/snapshots/](data/snapshots/) | The source files as downloaded, with dates and checksums |
| [api/](api/) | The API |
| [web/](web/) | The map and the page (React, MapLibre) |
| [notebook/](notebook/) | The recalculation notebook |
| [discovery/](discovery/) | What each source holds, where they disagree, and the methods chosen |
| [docs/](docs/) | How to close the data gaps, and how to measure instead of estimate |
| [CLAUDE.md](CLAUDE.md), [PRODUCT.md](PRODUCT.md) | The specification, and the design rules of the page |

## Rules of the calculation

- Green area is never subtracted from emissions. Yearly crops take up no net CO₂.
- A region is the sum of its districts. A plant counts in the district where it stands.
- Emissions from electricity are kept apart from direct emissions.
- What is missing is shown as missing, with the reason, never as zero.
- Published runs, their data and the factors behind them cannot be edited. A better factor is a new row with a higher `version`.

[etl/sectors.py](etl/sectors.py) calculates the figures and [etl/workings.py](etl/workings.py) explains them. A test checks that both give the same tonnes.

## Refresh the data

| To renew | Run |
|---|---|
| Source files | `uv run --group satellite python -m etl.run --refresh` |
| Satellite picture (5 GB of memory, up to half an hour) | `uv run --group satellite python -m etl.satellite_tiles` |
| Land cover and forest layers | `uv run --group satellite python -m etl.ground_tiles` |
| Peak greenness, with a Google Earth Engine account | `uv run --env-file .env --group gee python -m etl.greenness` |

For the last one, put `GEE_PROJECT_ID=your-project-id` in `.env` and sign in once with `uv run --group gee earthengine authenticate --auth_mode=localhost`.

## Put it online

[vercel.json](vercel.json) runs the page and the API on Vercel, over any PostgreSQL with PostGIS. Give `DATABASE_URL` an account that can only read. To load a new run, set `OWNER_DATABASE_URL` for one build.

## Licences

Code: [Apache 2.0](LICENSE). The project's own data and texts: [CC BY 4.0](DATA-LICENSE). Each source keeps its own licence, listed in [data/snapshots/index.json](data/snapshots/index.json).
