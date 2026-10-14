# T-0006: Make Panorama Firm requests resilient (jitter and retries)

- **Status:** done
- **Type:** feature
- **Milestone:** M2
- **Created:** 2026-10-14
- **Depends on:** nothing
- **Architecture impact:** none (behaviour only); relates to D-008, D-012

## Why

The lookup makes two requests (search, then listing) with a short sleep and no retry. A
single transient error, timeout or burst silently drops a station, and the sleep is not
real jitter. Across ~660 records this both loses data and risks hammering the site.

## Acceptance criteria

- [x] The anti-bot challenge page (empty `<title>` / ~15 KB / "Potwierdź") is detected and
      treated as a retryable failure, never as `no results`.
- [x] Each request retries on challenge, timeout, HTTP 5xx and URL errors with jittered
      backoff; defaults ≈3–4 attempts at 1–3 s (the challenge is IP-dependent, near-absent on a
      clean IP — T-0009).
- [x] No cookies are kept and no browser is used; the descriptive, overridable User-Agent is
      retained (the spike showed neither cookies nor a browser UA helped).
- [x] The delay between the two requests of a lookup, and between records, stays jittered;
      no two requests are sent back to back.
- [x] If every attempt is challenged, the case is recorded as `blocked` via T-0005, and a run
      over a sample never raises an unhandled exception.

## Out of scope

- Matching quality (T-0007).
- Cookie jars and browser-based fetching: the spike (T-0009) showed neither helps.
- Proxy rotation or parallel requests.

## Approach

Add `is_challenge(html)` and a backoff-schedule helper (both pure) plus
`fetch_with_retries(url)` to `enrich_contacts.py`, and route both the search and the listing
request through it. Add `tests/test_enrich.py` (standard-library `unittest`) for the two pure
helpers and record its command in `ARCHITECTURE.md`.

**Test-driven:** yes — `is_challenge` and the backoff schedule are pure and stated as inputs
and outputs; write their tests first.

## Test plan

- Unit-test `is_challenge` on a real challenge body and a real results body (both available
  under `data/pf_diagnostics/`), and the backoff schedule (bounded, increasing, jittered).
- Stub a fetch returning challenge, challenge, results; confirm the third attempt wins and no
  `blocked` row is written.
- Stub a fetch that always returns the challenge; confirm retries stop and a `blocked` row is
  written.

## Log

2026-10-14: Added `is_challenge`, `backoff_seconds`, `FetchFailed` and
`fetch_with_retries` (≈4 attempts, 1–3 s jittered) to `enrich_contacts.py`; both the search
and the listing request now go through it, and a permanent failure is recorded via T-0005 as
`blocked` (challenge) or `fetch error` (HTTP). Added `tests/test_enrich.py` (stdlib
`unittest`, 10 tests) and the `python3 -m unittest discover …` command to `ARCHITECTURE.md`.
Verified: 10 Python + 20 node tests pass, budget OK; a live two-record run on the clean IP
matched the real listing (phone 797638890) and logged only the genuine unmatched case.
