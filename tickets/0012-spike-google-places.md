# T-0012: Spike Google Places on the hardest addresses

- **Status:** ready
- **Type:** spike
- **Milestone:** M2
- **Created:** 2026-10-15
- **Depends on:** T-0008
- **Architecture impact:** may add a source and a decision; relates to D-016

## Why

340 of 662 stations still have no phone after Panorama Firm, and OSM is currently unreachable.
Google Places can return a phone and a website for a business. It is the riskier option: the
Google Maps Platform terms restrict caching and redistribution of place content, so this is a
small experiment on ~10 of the hardest records to judge quality and coverage before deciding
anything larger.

## Acceptance criteria

- [ ] A probe queries Google Places for ~10 of the hardest records (chosen from
      `data/pf_review.md`) and writes `data/google_probe.md` with, per record: the query, the
      chosen place, its address, phone and website, and the alternatives.
- [ ] The probe needs only `GOOGLE_API_KEY` and does not modify `data/contact_cache.json`.
- [ ] The report states, for the sample, how many yielded a phone and how many a website, and
      whether the chosen place looks like the right business (name/address check).
- [ ] One paragraph records the Google Maps Platform terms position (caching/redistribution).

## Out of scope

- Merging Google data into the shipped cache (decided after the spike).
- Any bulk run.

## Approach

A dev-only `scripts/google_places_probe.py` (Places API v1 `searchText`, field mask, standard
library, jitter + a small retry). Record ids come from `data/pf_review.md`, spread across the
failure reasons; falling back to `--ids`.

**Test-driven:** no — a spike; the output is findings, read from the report.

## Test plan

- Run with the default ~10 ids; read `data/google_probe.md`; spot-check two entries against the
  live business.

## Log
