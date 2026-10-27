# T-0018: Fill missing contacts from CEIDG and REGON

- **Status:** in-progress (code ready; the run waits for a token/key)
- **Type:** feature
- **Milestone:** M2
- **Depends on:** T-0008
- **Architecture impact:** Data (cache `_reg_checked`); records D-018

## Why

Panorama Firm and OSM left ~338 stations without a phone. CEIDG and REGON are permitted
official sources keyed by NIP, which every record has. But every record is now a cache hit, so
the main loop skips the registers — a token alone would do nothing. A dedicated fill pass is
needed, and REGON must reuse one session instead of logging in per NIP.

## Acceptance criteria

- [x] `--fill-registers` queries CEIDG then REGON for each record with no contact, marks it
      `_reg_checked`, and never re-queries Panorama Firm or OSM.
- [x] A record is marked only when a register actually replied, so a bad/expired token does not
      mark the whole register as done.
- [x] REGON logs in once per run and reuses the session (with a best-effort logout at the end).
- [x] Accepts `--ceidg-token` / `--regon-key`, or the `CEIDG_TOKEN` / `REGON_KEY` env vars.
- [x] `python3 -m unittest` (39) and the budget check pass; `--fill-registers` without a key
      errors cleanly.
- [ ] Run against the registers once a token/key is provided, then rebuild and report coverage.

## Out of scope

- Obtaining the token/key (the user's step).
- Panorama Firm and OSM (done / blocked).

## Approach

`register_contacts(record, use_ceidg, use_regon, ceidg_token, regon_key, nip_memo)` returns
`(result, answered)`; a `--fill-registers` block in the main loop merges the result and sets the
marker; `regon_session(key)` caches the BIR1.1 session id.

**Test-driven:** yes — the helper and the predicate are pure; tested with stubs.

## Test plan

- Unit tests for `register_contacts` (CEIDG hit, no reply, REGON fallback, memo, no NIP) and
  `needs_register_fill`.
- `--fill-registers` without a key prints "No source enabled".
- With a key: a `--limit` run marks records and merges phones; then the full run.

## Log

2026-10-27: Added `register_contacts`, `needs_register_fill`, the `--fill-registers` pass and a
shared REGON session (39 tests pass). Pending: the actual run with a CEIDG token / REGON key.
