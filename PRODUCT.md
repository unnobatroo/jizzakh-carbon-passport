# Product

<!-- impeccable:product-schema 1 -->

Facts come from the owner's brief, `CLAUDE.md` and the discovery reports. Lines marked *(inferred)* were not stated outright.

## Platform

web

## Stack

React, TypeScript and Vite with MapLibre GL JS and Apache ECharts, over a FastAPI service and PostGIS. Set by the specification.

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
- Intensity is labelled "Scope 1 / person", never net.
- Every figure has a low and a high bound, and a data tier.
- Steps in a series caused by data or by a plant are marked, so nobody reads them as policy.
- All runs so far are unpublished drafts, and the page must say so.
- District values other than cement are shares of regional totals.

## Brand Commitments

- Schibsted Grotesk, self-hosted. Lucide interface icons, Maki map symbols, OpenFreeMap background.
- Real places appear only as real photographs. Generated art is limited to small accents, made by the owner from a brief.

## Evidence on Hand

Inventory runs in the database, source copies in `data/snapshots/`, reports in `discovery/`. There are no testimonials, users or usage figures to quote.

## Product Principles

1. An analytical inspection tool, not a marketing site.
2. Show the range next to the figure.
3. Name what is missing in the same place as what is counted.
4. Separate what was measured from what was assumed.

## Accessibility & Inclusion

Colourblind-safe palettes, tabular figures, and every map action also available from the keyboard.
