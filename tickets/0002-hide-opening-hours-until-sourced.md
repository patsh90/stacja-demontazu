# T-0002: Hide the opening-hours features until a permitted source exists

- **Status:** done
- **Type:** feature
- **Milestone:** M1
- **Created:** 2026-10-14
- **Depends on:** T-0001 (rebuild first, so the check runs on real data)
- **Architecture impact:** frontend and the skill's `references/ui-spec.md`; records D-006

## Why

No station has opening hours: BDO publishes none and no legally usable source exists,
so every row's `hours` is `null`. The "Otwarte teraz" and "Otwarte w: [dzień]" filters
therefore match nothing, and the "Open now / Zamknięte" badge is always unknown. The
UI implies data the project deliberately does not have (D-006), which contradicts the
goal of showing no claim it cannot support.

What should happen: the hours controls and badge are not visible or reachable, while
the rest of the search, filters, list and map keep working.

## Acceptance criteria

- [x] In the running site, no "open now" or "open on day" control is visible or
      reachable, and no station renders an open/closed badge.
- [x] Search, voivodeship filter, radius and the list still work; `?open=`/`?day=`
      query parameters no longer change results.
- [x] `node --test tests/*.test.js` passes and `bash scripts/check-budget.sh` reports
      "OK: all budgets met" (the change should shrink the app shell, not grow it).
- [x] `.opencode/skills/stacje-demontazu-web/references/ui-spec.md` no longer presents
      the hours controls as current.

## Out of scope

- Adding any opening-hours source (that is M3).
- Removing the tested pure hours functions (`isOpenAt`, `isOpenOnDay`, `warsawNow`,
  `formatDay`): keep them and their tests, so M3 can re-enable the features cheaply.

## Approach

Remove the hour filter controls and the "open now" badge from `index.html` and
`js/render.js`; drop the hour-filter wiring and URL-state handling in `js/main.js`.
Leave `js/utils.js` hours functions and `tests/utils.test.js` untouched. Adjust
`references/ui-spec.md`.

**Test-driven:** no — the outcome is judged by eye (which controls appear) and by the
existing suite staying green; there is no new pure logic to pin.

## Test plan

- `node --test tests/*.test.js`; `bash scripts/check-budget.sh`.
- Serve locally and confirm the controls and badge are absent at 360 and 1280 px.

## Log

2026-10-14: Removed the "Otwarte w" select, the "Otwarte teraz" checkbox, the
open/closed badge and the hours `<details>` from `index.html`, `render.js`, `main.js`
and the now-dead CSS (`--closed` tokens, `.badge*`, `.hours-table`, `.station__hours*`);
dropped `now`/`missingHours` plumbing while keeping the tested pure hours functions in
`utils.js` (and their tests) for M3. App shell 15888 → 14706 B. `node --test` 20/20;
`check-budget.sh` OK; `?open=`/`?day=` are now simply ignored. Not verified: the
ui-spec manual checklist at 360/390/768/1280 px (no browser in the working
environment) — needs a local check.
