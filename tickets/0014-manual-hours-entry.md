# T-0014: Manual hours entry and hours filter

- **Status:** done
- **Type:** feature
- **Milestone:** M2
- **Created:** 2026-10-15
- **Depends on:** T-0013
- **Architecture impact:** Data (`data/manual_contacts.json` gains `hours`); records D-017

## Why

Opening hours are the other half of the finish line, and BDO publishes none, so the only
permitted route is to enter them by hand. The manual tool should capture them exactly — seven
days, never guessed — and let the worker filter by whether a station has hours yet.

## Acceptance criteria

- [x] The tool shows seven per-day inputs (pn–nd) per station, prefilled with existing hours.
- [x] Accepts `8-16`, `8:00-16:00`, `8-12,13-16`, `24h`, `nieczynne`; an empty day means
      closed; nonsense is rejected with an error and nothing is saved.
- [x] Saving writes normalized hours to `data/manual_contacts.json`; "Wyczyść godziny" removes
      them.
- [x] Filters "Bez godzin" / "Z godzinami" and a `godziny` count are shown.
- [x] `build_data.py --manual` writes manual hours as row index 9 (a 7-element list or null),
      with priority over the record.
- [x] `python3 -m unittest` and `node --test tests/*.test.js` pass; the budget check passes.

## Out of scope

- Scraping hours from any source.
- Restoring the shipped site's hours UI (removed in T-0002; M3 decides whether it returns).

## Approach

Add `normalize_day_hours`, `pretty_day` and `merge_hours` to `build_data.py`; extend
`manual_ui.py` with the seven inputs, a lazy-free hours block, an `hours`-aware save (absent =
untouched, null = clear) and the two new filters.

**Test-driven:** yes — the parsers and the merge are pure; written first.

## Test plan

- Unit tests for `normalize_day_hours` (valid, ranges, `24h`, closed, past-midnight, invalid),
  `pretty_day`, and `merge_hours` priority.
- API check via curl: save hours, read them back, reject bad hours, clear with null.
- `build_data.py --manual <temp>` writes the hours into row index 9.

## Log

2026-10-15: Added `normalize_day_hours`, `pretty_day`, `merge_hours` (+4 tests, 33 total) and the
hours UI + filter in `manual_ui.py`. Verified by curl (save → normalized, `hours:null` clears,
invalid → HTTP 400) and by `build_data.py --no-geocode --manual <temp>` writing the 7-element
list into row index 9. Note: `save_contact` now treats an absent phone/website as "leave
unchanged", so a partial update cannot wipe other fields.
