# T-0008: Run Panorama Firm across the register and commit the contact cache

- **Status:** done
- **Type:** feature
- **Milestone:** M2
- **Created:** 2026-10-14
- **Depends on:** T-0005, T-0006, T-0007
- **Architecture impact:** Data (`data/contact_cache.json`, `data/pf_review.md`) and the build output

## Why

The milestone's value exists only once the whole register has been through the improved
scraper and the results are in the shipped data. Until then every station still shows no
phone and no website.

## Acceptance criteria

- [x] `python3 scripts/enrich_contacts.py --panoramafirm` completes over all records in
      `data/source/bdo-all.json`; an interrupted run resumes from the cache without
      re-querying known records.
- [x] `data/contact_cache.json` is committed; `data/pf_review.md` lists every skipped or
      failed case.
- [x] `python3 scripts/build_data.py` merges the cache; `data/report.md` states how many
      stations have a phone and a website, and `data/pf_review.md` how many lookups were
      ambiguous or failed.
- [x] `node --test tests/*.test.js` passes and `bash scripts/check-budget.sh` is unchanged.
- [x] A spot-check of five matched stations shows their phone/website on the real listing.

## Out of scope

- CEIDG/REGON (parked, D-012).
- Publishing (M5).

## Approach

Run the full enrichment (long and jittered); read `data/pf_review.md`; if the ambiguous or
failed share is high, go back to T-0007 before finishing. Then rebuild and commit.

**Test-driven:** no — an operational run; verified by the coverage numbers and spot-checks.

## Test plan

- Full run, then `python3 scripts/build_data.py`.
- Read `data/report.md` coverage; open `data/pf_review.md`.
- Spot-check five records against their live listings.

## Log

2026-10-14: Ran Panorama Firm across the register in resumable batches. The run was stopped
twice by the environment (background jobs do not survive a session restart); cache
checkpointing every 25 records preserved progress, and a final foreground pass finished all
842 jobs in 19m31s. 830 cache entries: 401 with a phone, 146 with a website. After
`build_data.py`: 662 shipped rows, **322 with a phone (49%) and 116 with a website (18%)**.

`data/pf_review.md` holds 100 cases — `no results` 33, `ambiguous` 24, `address mismatch` 24,
`no contact` 18, `fetch error` 1 — with HTML snapshots under `data/pf_diagnostics/`
(gitignored). Spot-check: five re-looked-up stations returned the same phone as the cache
(5/5). Tests 20 + 22 pass; `stations.json` 36 KB (limit 80 KB).
