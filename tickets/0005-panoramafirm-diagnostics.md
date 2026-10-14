# T-0005: Save a diagnostic snapshot for every failed or unmatched lookup

- **Status:** draft
- **Type:** feature
- **Milestone:** M2
- **Created:** 2026-10-14
- **Depends on:** nothing
- **Architecture impact:** Data section (`data/pf_diagnostics/`, `data/pf_review.md`); records D-013

## Why

When the Panorama Firm lookup returns nothing, or two listings tie, the search page, the
candidate list and the fetched listing are all discarded. Diagnosing a missing or wrong
phone means re-running the lookup by hand. The scraper needs to leave evidence of what it
saw and why it gave up.

## Acceptance criteria

- [ ] With `--panoramafirm`, every lookup that fails, returns no candidate, or is ambiguous
      writes the search-result HTML and, when a listing was fetched, its HTML, under
      `data/pf_diagnostics/<id>/`.
- [ ] Each such case adds one row to `data/pf_review.md`: record id and name, the city and
      street used, the constructed search URL, and the reason (`no results` / `ambiguous` /
      `fetch error`).
- [ ] `data/pf_review.md` is rewritten each run and committed; `data/pf_diagnostics/` is
      gitignored.
- [ ] `--no-diagnostics` disables both.
- [ ] `scripts/pf_screenshot.py` is an optional, documented, dev-only script that renders a
      given diagnostic URL to a PNG with a headless browser; nothing else imports it.

## Out of scope

- Fixing the matching itself (T-0007).
- The full register run (T-0008).
- Bundling a browser; the PNG script may require a tool the user installs.

## Approach

Add a small diagnostics sink to `enrich_contacts.py` (write HTML, collect review rows) and
call it from `panoramafirm_lookup` at its failure and ambiguity points. Keep
`pf_screenshot.py` separate so the pipeline stays standard-library-only. Add
`data/pf_diagnostics/` to `.gitignore`.

**Test-driven:** no — the output is files judged by eye; verified with a small forced run.

## Test plan

- Run `--limit` on a temp copy with one name that cannot match; check the folder, the HTML
  and the review row.
- Run with `--no-diagnostics`; confirm nothing is written.

## Log
