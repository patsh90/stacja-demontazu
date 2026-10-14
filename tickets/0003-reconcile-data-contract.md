# T-0003: Reconcile the data contract across pipeline, frontend and docs

- **Status:** done
- **Type:** chore
- **Milestone:** M1
- **Created:** 2026-10-14
- **Depends on:** nothing
- **Architecture impact:** none beyond the contract note; records D-003, D-004

## Why

The written contract has drifted from the code, which invites wrong edits:

- `PROMPT.md` still describes `v: 1`, a CSV input, a 15 KB app budget and `/data/`
  absolute URLs; the code ships `v: 2` (with `website`), reads BDO JSON, enforces
  20 KB, and uses relative URLs.
- `README.md`, `.opencode/skills/stacje-demontazu-web/references/data-contract.md`,
  `toStation()` in `js/utils.js` and `build_data.py` should all state the same `v: 2`
  format, the same `src` values and the same budgets — verify they do, and fix where
  they do not.

## Acceptance criteria

- [x] `PROMPT.md` is either updated to the current contract or clearly marked as the
      original brief and superseded, pointing to where the contract lives now; it no
      longer contradicts the code.
- [x] `README.md`, `references/data-contract.md`, `toStation()` and `build_data.py`
      name the same version (`v: 2`), the same row indexes (`website` at 11) and the
      same `src` values (`bdo`, `ceidg`, `osm`, `panoramafirm`, `www`, `manual`).
- [x] The stated budgets match `scripts/check-budget.sh` (20 KB app shell, 80 KB data,
      50 KB Leaflet).
- [x] A grep for the stale values (`"v": 1`, `15 KB`, "CSV") finds no live claims.

## Out of scope

- Changing the contract itself, or the frontend's handling of it.
- Removing `v: 1` compatibility in `toStation()` (an open question in ARCHITECTURE.md).

## Approach

Read the four documents and the two code sites together; make them agree. Prefer one
authoritative place (the skill's `references/data-contract.md`) and point the others
at it rather than repeating the table.

**Test-driven:** no — documentation; verified by reading and grep.

## Test plan

- `grep -rn '"v": 1\|15 KB\|requirements.txt' README.md PROMPT.md .opencode/skills/` and
  confirm nothing stale remains, or that what remains is explicitly historical.
- `node --test tests/*.test.js` unaffected.

## Log

2026-10-14: Landed the implemented `v: 2` work on `main`: `website` at row index 11 in
`build_data.py`, `toStation()`, `render.js` and the station template; the contract note
and README updated; `node --test` (20) and the budget check pass. `PROMPT.md` is still
stale (v1 / CSV / 15 KB) and is the remaining part of this ticket.

2026-10-14: Finished. Added a "Superseded brief" banner to `PROMPT.md` and inline
supersede notes at the load-bearing spots (v2, BDO JSON input, 20 KB budget, relative
URLs, no `requirements.txt`/shapely/PRG step); fixed the contract block to `v: 2` with
`website` at index 11 and the full `src` list. README now points at `ARCHITECTURE.md`
rather than `PROMPT.md` for the contract, and both README and the skill's
`data-contract.md` list `panoramafirm`. Verified `toStation()` (website index 11,
default `null`) and `build_data.py` agree. `grep '"v": 1'` finds nothing; the remaining
"15 KB" / "requirements.txt" hits are explicit supersede or negation notes.
`node --test` 20/20; budget OK.
