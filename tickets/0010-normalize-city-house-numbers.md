# T-0010: Normalize BDO localities that carry a house number

- **Status:** draft
- **Type:** bug
- **Milestone:** none (a bug in shipped data)
- **Created:** 2026-10-14
- **Depends on:** nothing
- **Architecture impact:** Data (`stations.json` `city`); may touch the geocode cache

## Why

Some BDO records put "village /number" (e.g. "Przesiadłów /99") in the locality field.
`build_data.split_street_city` handles "village 99" but not "/99" or "-99", so values like
"Przesiadłów /99" reach `data/stations.json` and are shown on the site. It also weakens
Panorama Firm matching (worked around locally in `enrich_contacts._pf_city`, T-0007).

## Acceptance criteria

- [ ] No `city` value in `data/stations.json` contains a trailing house number.
- [ ] "Przesiadłów /99" and "Wólka - 12a" become city "Przesiadłów" / "Wólka", with the number
      moved to `street` (or dropped when a street is already present).
- [ ] Geocode-cache keys for the affected records are refreshed, or the affected records are
      confirmed to still geocode; the kept count changes only by those rows.
- [ ] `node --test tests/*.test.js` and `bash scripts/check-budget.sh` pass.

## Out of scope

- The Panorama Firm matching itself (T-0007 has a local workaround).

## Approach

Extend `split_street_city` to treat "/N" and "-N" like " N"; rebuild, then re-geocode only the
keys that changed. Add a small Python test for the parsing.

**Test-driven:** yes — the parsing is pure and stated as inputs and outputs.

## Test plan

- Unit tests for the new locality forms (importing `build_data` into `tests/test_enrich.py`, or a
  new `tests/test_build.py`).
- Rebuild and grep `data/stations.json` for a space-then-slash in the city field.

## Log
