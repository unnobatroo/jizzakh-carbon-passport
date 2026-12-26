#!/bin/sh
# Creates the tables, then adds this version's run unless it is already there. Used by Docker Compose and by the Vercel build.
set -e
alembic -c db/alembic.ini upgrade head
python -m etl.run --tag baseline-6 --if-missing
