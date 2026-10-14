# T-0004: Land the BDO fetch and contact-enrichment pipeline

- **Status:** draft
- **Type:** feature
- **Milestone:** M1
- **Created:** 2026-10-14
- **Depends on:** nothing
- **Architecture impact:** System overview and External dependencies; records D-002, D-008

## Why

`scripts/fetch_bdo.py` and `scripts/enrich_contacts.py` exist and work but are
uncommitted/untracked, so the pipeline that produces the shipped data is not in the
repository history. The build depends on them; the project is not reproducible without
them.

## Acceptance criteria

- [ ] `scripts/fetch_bdo.py` and `scripts/enrich_contacts.py` are committed.
- [ ] `python3 -m py_compile scripts/*.py` succeeds for all scripts.
- [ ] A `--limit N` enrichment run against a temp copy of the source (never the real
      `data/source/`) completes and writes phone/website where a source returns them,
      leaving the rest absent; no invented values.
- [ ] README documents the fetch → enrich → build order and the CEIDG/REGON keys, the
      `--panoramafirm` opt-in and its ToS caveat, and the `--no-geocode` offline build.

## Out of scope

- Running the full enrichment for the whole register (that is M2, and needs keys).
- The Panorama Firm licensing question (parking lot).

## Approach

Commit the two scripts, run the offline smoke run against a temp source directory, and
align README wording with what the scripts actually do.

**Test-driven:** no — network scripts; verified by compilation, a limited run and the
documented dry run.

## Test plan

- `python3 -m py_compile scripts/fetch_bdo.py scripts/enrich_contacts.py`.
- `python3 scripts/enrich_contacts.py --source-dir <tmp> --cache <tmp> --limit 3
  --no-ceidg --no-regon --panoramafirm` on a temp copy, to prove the write-back and
  that the real `data/source/` is untouched.
- `python3 scripts/enrich_contacts.py --source-dir <tmp> --no-ceidg --no-regon
  --no-osm --panoramafirm` to show it exits non-zero with "No source enabled" when
  every source is off.

## Log
