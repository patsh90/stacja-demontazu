# T-0017: Export the dataset for external refinement

- **Status:** done
- **Type:** chore
- **Milestone:** M2
- **Created:** 2026-10-20
- **Depends on:** T-0013
- **Architecture impact:** none (an output folder, `export_agent/`)

## Why

The remaining contact work (339 stations without a phone, 546 without a website, all 662
without hours) is being handed to another agent to refine. It needs the data in a portable
form plus an explanation of provenance, formats, allowed sources and how to hand results back.

## Acceptance criteria

- [x] `export_agent/stations.csv` holds every shipped station with id, NIP, name, address,
      voivodeship, coordinates, current phone/website/hours, and which fields are missing.
- [x] `export_agent/README.md` explains what the data is, the columns, the hours format, the
      permitted sources (and the forbidden ones), and the exact shape to return results in.
- [x] The export is reproducible with `uv run --no-project python3 scripts/export_agent.py`.
- [x] Row count matches `data/stations.json`.

## Out of scope

- Filling the data itself; any scraping.

## Approach

`scripts/export_agent.py` joins `data/stations.json` with `data/source/bdo-all.json` (for NIP)
and writes the CSV. The explanation is written by hand.

**Test-driven:** no — a data export; verified by row count and a spot-check.

## Test plan

- Run the export; confirm the row count equals `stations.json` and a known row looks right.

## Log

2026-10-20: Rebuilt with `build_data.py --no-geocode` so manual entries are included, then
exported 662 rows. `uv run --no-project python3 scripts/export_agent.py`.
