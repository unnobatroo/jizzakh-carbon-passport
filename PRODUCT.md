# Product

<!-- impeccable:product-schema 1 -->

Facts come from the owner's brief, `CLAUDE.md` and the discovery reports. Lines marked *(inferred)* were not stated outright.

## Platform

web

## Stack

React, TypeScript and Vite with MapLibre GL JS (through react-maplibre) and Base UI popovers, over a FastAPI service and PostGIS. Set by the specification.

## Users

- Staff of the National Center for Climate Change in Tashkent, who need district figures they can defend.
- Climate auditors and policymakers, to whom the Center presents the results.
- They read it at a desk or on a meeting-room screen in daylight *(inferred)*.

## Product Purpose

A carbon passport for each of the 13 districts of Jizzakh Region, 2015 to 2025. It works when a reader can say how large a figure is, how sure it is, where it came from and what is missing.

## Positioning

It reconstructs district history from open data, books cement plants as separate sources, and shows its own gaps. It never subtracts green area from emissions.

## Capabilities and Constraints

- Four separate figures: Scope 1, Scope 2, land use, net balance. Scope 2 is never part of the net balance.
- Emissions per person are direct emissions only, and the page says so.
- Every figure has a low and a high bound, and a data tier.
- Steps in a series caused by data or by a plant are marked, so nobody reads them as policy.
- All runs so far are unpublished drafts, and the page must say so.
- District values other than cement are shares of regional totals.
- Anyone can repeat the calculation from the Excel workbook the page offers.

## Brand Commitments

- A real Sentinel-2 map (`etl/satellite_tiles.py`) stays in view beside a column of cards. Each card answers one question, its heading is the answer, and a list on the map chooses among nine figures. Pointing at a district shows what its emissions are made of.
- The interface is in plain Russian, with terms from the national inventory.
- Every number carries a small numbered source, and the last card lists the sources under the same numbers.
- Golos Text, self-hosted, because Schibsted Grotesk has no Cyrillic. Lucide icons. Radix colours: each colour means one source of emissions, everything else is ink.
- Real places appear only as real photographs. Generated art is limited to one tortoise (`web/src/Tortoise.tsx`), made by the owner from a brief.

## Evidence on Hand

Inventory runs in the database, source copies in `data/snapshots/`, reports in `discovery/`. There are no testimonials, users or usage figures to quote.

## Product Principles

1. An analytical inspection tool, not a marketing site.
2. Show the range next to the figure.
3. Name what is missing in the same place as what is counted.
4. Separate what was measured from what was assumed.
5. Few words, said once. Explanations wait behind an "i"; calculations and sources open from the figure they explain.

## Accessibility & Inclusion

Colourblind-safe palettes, tabular figures, and every map action also available from the keyboard.
