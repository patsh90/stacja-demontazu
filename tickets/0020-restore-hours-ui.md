# T-0020: Restore the opening-hours UI on real data

- **Status:** done <!-- draft | ready | in-progress | done | dropped -->
- **Type:** feature
- **Milestone:** M3
- **Created:** 2026-11-26
- **Depends on:** T-0019
- **Architecture impact:** records D-019 (reverses D-006); the skill's `references/ui-spec.md`

## Why

T-0019 brought real opening hours for 201 of 662 stations from the permitted-source
refinement. The hours UI has been hidden since T-0002 (D-006) precisely until a permitted
source exists — the user decided it now does and chose to restore the UI immediately,
which starts M3's decision work early.

## Acceptance criteria

- [x] The filters panel offers "Otwarte teraz" and "Otwarte w [dzień]", both working and
      shareable via `?open=1` / `?day=N`.
- [x] A station with hours shows an "Otwarte teraz"/"Zamknięte" badge and an expandable
      hours table with today bold and labelled "(dziś)"; a station without hours shows
      "Godziny otwarcia: brak danych".
- [x] The status line accounts for stations dropped by the hours filters
      ("Pominięto N … bez godzin otwarcia") and the filters badge counts all active filters.
- [x] `node --test tests/*.test.js`, the Python tests and `bash scripts/check-budget.sh`
      pass.

## Out of scope

- Sourcing hours for the 461 stations still without them.
- Changes to `utils.js` or the data contract (the pure logic and tests survived T-0002).

## Approach

Restore the UI exactly as T-0002 removed it, from `git show a09c524^` (no later commit
touched those files, so the restore applies cleanly): the filters controls and footer text
in `index.html`, the badge and hours table in `js/render.js`, the filter wiring and URL
state in `js/main.js`, and the badge/hours/check styles and tokens in `css/style.css`.
Update `references/ui-spec.md` and record D-019.

**Test-driven:** no — the pure logic (`isOpenAt`, `isOpenOnDay`, `warsawNow`, `formatDay`)
and its tests already exist; the restored parts are DOM wiring judged by eye plus the
existing suite.

## Test plan

- Full suite and budget check.
- Serve locally: filter "Otwarte teraz" narrows the list; `?open=1&day=2` survives a
  reload; a station with hours (e.g. ADREX, Głogów) shows badge and table; a station
  without shows "brak danych".

## Log

- 2026-11-26: Verified from history that only T-0002 touched the four frontend files
  since the starter, so `git checkout a09c524^ -- index.html js/render.js js/main.js
  css/style.css` restores exactly the hours features (diff reviewed: 146 insertions,
  21 deletions, all hours-related).
- 2026-11-26: `node --test` 20/20; `python3 -m unittest` 39 OK; budget OK (app shell
  15 906 B of 20 480). Served on :8000: the page contains the two filter controls, the
  badge span and the hours `<details>`, and main.js wires openNow in all ten places the
  conventions require (state, els, listener, render, status, count, sync, URL read/write,
  hasActiveSearch). Not verified by eye: the ui-spec manual checklist at 360/390/768/1280 px
  in light and dark — no browser in this environment; the user checks locally (as T-0002
  also noted for its reverse change).
