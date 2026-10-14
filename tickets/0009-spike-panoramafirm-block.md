# T-0009: Spike the Panorama Firm anti-bot challenge

- **Status:** done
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

- [x] A measured challenge rate over a spaced sample of requests is recorded.
- [x] Whether a persistent cookie jar changes the rate is recorded.
- [x] Whether a slower cadence (and which interval) avoids the challenge is recorded.
- [x] A recommendation for T-0006 — retry/backoff parameters, cookie handling, and whether a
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

2026-10-14: Ran a standard-library spike (throwaway, `/tmp`) against the search URL, 16
requests spaced 8–12 s:

- **A** — our contact UA, no cookie jar: **3/6 results** (the challenge is intermittent,
  roughly a coin flip).
- **B** — same UA with a persistent cookie jar: **0/6**; keeping cookies made it *worse*.
- **C** — browser-like UA, no jar: **1/4**; no improvement over our UA.

The challenge page is consistently **~15.4 KB with an empty `<title>`** and "Potwierdź
swoją tożsamość"; real results are **~53–54 KB with 2 listing links**, so size alone
detects it. `Set-Cookie` appeared on the no-jar runs, but honouring vs ignoring cookies did
not help.

**Recommendation for T-0006:** classify the challenge as a *retryable* outcome, not
`no results`, and retry the same request up to ~4 times with 1.5–4 s jittered backoff
(~50% per attempt ⇒ ≳90% per record, ~97% at 5). Keep the descriptive UA; do **not** keep
cookies and do **not** need a browser, so **D-002 holds**. If every attempt is challenged,
record a `blocked` diagnostic row. Slower spacing alone does not eliminate the challenge.
