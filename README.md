# Jizzakh carbon passport

Open greenhouse gas inventory for the 13 districts of Jizzakh Region, Uzbekistan, built with the National Center for Climate Change in Tashkent.

**Status:** discovery, waiting for sign-off. There is no inventory here yet, only evidence about the data.

| Read | For |
|---|---|
| [discovery/01-data-audit.md](discovery/01-data-audit.md) | What each source returned for Jizzakh |
| [discovery/02-source-contradictions.md](discovery/02-source-contradictions.md) | Where the sources disagree, and which one we use |
| [discovery/03-architecture-and-plan.md](discovery/03-architecture-and-plan.md) | Methods, schema, map concept, phases |
| [discovery/results/](discovery/results/) | Script output and the district name table |

`CLAUDE.md` is the project specification as first written. The discovery reports list the places where live data argues for changing it.

```sh
uv run discovery/sanity_check.py --odiac   # Zafarobod against Zomin, live data, about a minute
```
