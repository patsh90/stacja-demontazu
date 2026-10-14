# T-0006: Make Panorama Firm requests resilient (jitter and retries)

- **Status:** draft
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

- [ ] Each HTTP request retries on timeout / HTTP / URL errors with exponential backoff plus
      jitter, up to a configurable attempt count, logging every attempt.
- [ ] The delay between the two requests of a lookup, and between records, is jittered
      within a documented range; no two requests are sent back to back.
- [ ] A run over a sample shows the retry/backoff path in the log and never raises an
      unhandled exception; a permanent failure becomes a `fetch error` diagnostic row (T-0005).
- [ ] The User-Agent and headers stay descriptive and overridable.

## Out of scope

- Matching quality (T-0007).
- Proxy rotation or parallel requests.

## Approach

Extract the delay/backoff schedule into a pure helper (attempt number → seconds) and a
`fetch_with_retries(url)` wrapper used by both requests in `enrich_contacts.py`.

**Test-driven:** no — there is no Python test harness yet and the change is mostly timing
and network behaviour; verified by a forced-failure run and by logging the delays. (If a
Python test harness is added in T-0007, the pure helper can be covered there.)

## Test plan

- Point one lookup at a non-existent path; confirm retries, backoff and a `fetch error`.
- Time a small run to confirm the delays are jittered, not fixed.

## Log
