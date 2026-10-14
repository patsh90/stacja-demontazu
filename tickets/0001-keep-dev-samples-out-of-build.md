# T-0001: Keep development samples out of the production build

- **Status:** draft
- **Type:** bug
- **Milestone:** M1
- **Created:** 2026-10-14
- **Depends on:** nothing
- **Architecture impact:** Data section (`data/source/`); records D-009

## Why

`scripts/build_data.py` globs `data/source/*.json`, which includes
`data/source/bdo-sample.json` — a 10-record development sample. Those records are
merged into the real build: `data/report.md` says "Records read: 852" while
`data/source/bdo-all.json` holds 842. The sample's names all duplicate real records,
so the damage is currently hidden by dedupe, but the build is not reproducible from
production data alone and a future sample could leak into the shipped file.

What should happen: the build reads production inputs only, and the read count equals
the BDO export count.

## Acceptance criteria

- [ ] `python3 scripts/build_data.py --no-geocode` reports "Records read: 842" (the
      item count of `data/source/bdo-all.json`), not 852.
- [ ] `data/source/` contains only production inputs; the sample is moved elsewhere
      (e.g. `data/samples/`) or explicitly excluded.
- [ ] `data/stations.json` is rebuilt and still passes `bash scripts/check-budget.sh`.
- [ ] README states where development samples live.

## Out of scope

- Re-fetching or re-verifying the BDO data itself.
- Geocoding accuracy (parking lot).

## Approach

Move `data/source/bdo-sample.json` to `data/samples/` (and keep
`data/stations.sample.json` out of `data/source/`), so the existing
`data/source/*.json` glob stays simple. Update README and the domain skill's starter
notes if they point at the old path.

**Test-driven:** no — this is data/file wiring with no logic of its own; the report
count is the verification.

## Test plan

- Run `python3 scripts/build_data.py --no-geocode` and read "Records read".
- `node --test tests/*.test.js` and `bash scripts/check-budget.sh` still pass.

## Log
