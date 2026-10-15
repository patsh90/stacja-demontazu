# T-0011: Fill missing contacts from OpenStreetMap

- **Status:** in-progress
- **Type:** feature
- **Milestone:** M2
- **Created:** 2026-10-15
- **Depends on:** T-0008
- **Architecture impact:** Data (`data/contact_cache.json` gains an `_osm_checked` marker); records D-016

## Why

After the Panorama Firm run, 340 of 662 shipped stations still have no phone. OpenStreetMap
is a permitted source, needs no key, and its `osm_lookup` already exists — it was simply
never reached, because every record is now a cache hit and the main loop does not fall
through to OSM. This ticket adds a fill pass so the gaps are tried against OSM.

## Acceptance criteria

- [ ] A `--fill-osm` run queries OSM once for every record whose cache entry has no phone and
      no website, marks it `_osm_checked`, and never re-queries Panorama Firm.
- [ ] OSM hits are merged with `src: "osm"`; a record with no OSM hit keeps its existing state
      and is not queried again on the next run.
- [ ] The run prints a progress bar with elapsed time and ETA, and reports coverage before and
      after (`data/report.md`).
- [ ] No wrong phone/website is introduced (name match only, as in `osm_lookup`).
- [ ] `python3 -m unittest` and `node --test tests/*.test.js` pass; the budget check passes.

## Out of scope

- Panorama Firm (done in T-0005…T-0008).
- CEIDG/REGON (need a token/key).

## Approach

Add `--fill-osm` to `enrich_contacts.py`: in the main loop, when a cached record lacks both a
phone and a website and is not `_osm_checked`, look up its coordinates in the geocode cache,
call `osm_lookup`, merge, and set `_osm_checked`; checkpoint as usual. Change `found` to count
entries with a phone or website, so the `_osm_checked` marker is not mistaken for a contact.

**Test-driven:** partly — the "should this record be OSM-checked?" predicate and the merge are
pure and will be tested; the network call is verified by a limited run.

## Test plan

- Unit tests for the predicate and the `_osm_checked` merge.
- A `--fill-osm --limit 20` run showing the marker and the progress/ETA line.
- Full `--fill-osm` run, then `build_data.py`, comparing coverage before/after.

## Log

2026-10-15: Added `--fill-osm` (an OSM-only pass with an `_osm_checked` marker that never
re-queries Panorama Firm) and `needs_osm_fill` (+3 tests; 25 total). The first run was stopped:
**all three Overpass mirrors were failing** (HTTP 429/500/504), and the first version wrongly
marked records `_osm_checked` even when the service failed. Fixed to mark only on a definitive
answer (`osm is not None`), and the 12 bogus markers from that run were removed from the cache.
The full fill run is **deferred until Overpass recovers**; `--fill-osm` is ready to run then.

**Blocked:** Overpass service availability.

**Acceptance status:** code and tests done; the full run (and its before/after coverage report)
is pending.
