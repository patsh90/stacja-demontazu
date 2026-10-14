# T-0009: Spike the Panorama Firm anti-bot challenge

- **Status:** ready
- **Type:** spike
- **Milestone:** M2
- **Created:** 2026-10-14
- **Depends on:** nothing
- **Architecture impact:** may add a decision (D-002 stdlib / D-013 browser) once known

## Why

T-0005's first live run showed that Panorama Firm intermittently serves an identity-challenge
page ("Potwierdź swoją tożsamość", empty `<title>`, ~15 KB) instead of search results
(~40–54 KB). Before choosing how T-0006 should retry, we need to know whether plain retries
or a slower cadence clear it, or whether cookies or a real browser are required.

## Acceptance criteria

- [ ] A measured challenge rate over a spaced sample of requests is recorded.
- [ ] Whether a persistent cookie jar changes the rate is recorded.
- [ ] Whether a slower cadence (and which interval) avoids the challenge is recorded.
- [ ] A recommendation for T-0006 — retry/backoff parameters, cookie handling, and whether a
      browser is needed — recorded in this ticket's log (and a decision in `ARCHITECTURE.md`
      if it changes D-002 or D-013).

## Out of scope

- Production code changes; a throwaway script is fine.

## Approach

A small standard-library script in `/tmp`: a detection heuristic (size + empty title +
`Potwierdź`/`captcha`), then (a) a spaced sample with the current headers, (b) the same with a
persistent `http.cookiejar`, (c) the same with a browser-like User-Agent. Record response
headers (`Set-Cookie`) and whether a listing link appears.

**Test-driven:** no — a spike; the output is findings.

## Test plan

- Print a summary table of challenge rate per configuration; decide from the numbers.

## Log
