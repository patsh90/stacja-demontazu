# T-0005: Save a diagnostic snapshot for every failed or unmatched lookup

- **Status:** done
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

- [x] With `--panoramafirm`, every lookup that fails, returns no candidate, matches but
      yields no contact, or is ambiguous writes the page HTML under
      `data/pf_diagnostics/<id>/`: `search.html` for search-stage cases, `listing.html`
      when a listing page was fetched.
- [x] Each such case adds one row to `data/pf_review.md`: record id and name, the city and
      street used, the constructed URL, and the reason (`no results` / `no contact` /
      `ambiguous` / `fetch error`).
- [x] `data/pf_review.md` is rewritten each run and committed; `data/pf_diagnostics/` is
      gitignored.
- [x] `--no-diagnostics` disables both.
- [x] `scripts/pf_screenshot.py` is an optional, documented, dev-only script that renders a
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

2026-10-14: Added a `Diagnostics` sink to `enrich_contacts.py` (`--diagnostics-dir`,
`--review`, `--no-diagnostics`); `panoramafirm_lookup` now records `no results`,
`no contact`, `ambiguous` and `fetch error` with the page HTML. `pf_review.md` is
rewritten per run; `data/pf_diagnostics/` added to `.gitignore`. `scripts/pf_screenshot.py`
is the dev-only PNG helper. Verified: a live run wrote `search.html` + a review row and
`--no-diagnostics` wrote neither; a stubbed run proved `no contact` → `listing.html`,
`ambiguous` → `search.html`, `no results` → `search.html`. tests 20/20; budget unchanged.

The diagnostics immediately earned their keep: Panorama Firm now serves an intermittent
anti-bot page ("Potwierdź swoją tożsamość", empty `<title>`), so a lookup can return "no
results" purely from the block, not from a missing listing. Detecting and handling that
page is T-0006.
