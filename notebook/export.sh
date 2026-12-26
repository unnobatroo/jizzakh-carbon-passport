#!/bin/sh
# Writes the page the site serves. Run it after a change here; a test compares the two.
set -e
cd "$(dirname "$0")"  # marimo looks for passport.css in the folder it starts from
uv run marimo export html-wasm passport.py -o ../web/public/notebook.html --single-file --force
