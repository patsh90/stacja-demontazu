# T-0019: Import the refined contacts (final.json) into the shipped data

- **Status:** done <!-- draft | ready | in-progress | done | dropped -->
- **Type:** chore
- **Milestone:** M2
- **Created:** 2026-11-26
- **Depends on:** T-0017
- **Architecture impact:** none (the manual-contacts flow per D-017 absorbs the results)

## Why

The external refinement agent (handed its work by T-0017) returned `final.json` in the
repo root: 578 entries in the manual-cache shape (`id -> {phone, website, hours}`),
covering 395 phones, 262 websites and 201 hour rows. The user wants to check the site
locally with this data. The documented way back in is the manual cache, which
`build_data.py` applies with priority over scraped values (D-017).

## Acceptance criteria

- [x] Every `final.json` entry with a phone, website or hours appears in the rebuilt
      `data/stations.json` (verified by counts and spot checks, not by eye alone).
- [x] No existing value is lost: no station keeps a scraped value only because the
      import erased it; the 4 hand-entered manual entries keep their exact form
      (including the `+48` prefix on 000022451).
- [x] Imported contacts carry `src: "manual"`.
- [x] `node --test tests/*.test.js`, the Python tests and `bash scripts/check-budget.sh`
      all pass; `python3 -m http.server 8000` serves the site with the new contacts.

## Out of scope

- Showing opening hours in the UI (D-006 still hides it; a separate decision).
- Provenance checks per entry — the refinement README restricted the agent to permitted
  sources; trusting the hand-back is the user's call, made by supplying the file.
- Committing `final.json` itself (stays untracked in the repo root until the user says).

## Approach

One-off merge: `final.json` into `data/manual_contacts.json`, keeping existing
hand-entered entries as they are (they were verified by hand; `final.json` merely
round-trips them, minus one `+48`), adding every final entry that has at least one
non-empty value. Then rebuild with
`uv run --no-project python3 scripts/build_data.py --no-geocode` (geocode cache is
committed, so no network), run the checks, and serve locally.

**Test-driven:** no, because this is a data merge with no new logic; counts and spot
checks verify it.

## Test plan

- Compare coverage counts (phone/website/hours) in `stations.json` before and after.
- Spot-check three ids from `final.json` in the rebuilt rows.
- Full test suite and budget check; serve and load the page.

## Log

- 2026-11-26: Validated the hand-back before merging: 578 entries, all ids present in
  `stations.json` (662), all hours well-formed, no all-closed hour rows, and no entry
  that would erase an existing scraped phone/website (empty strings fall through in
  `merge_contact`).
- 2026-11-26: Merged into `data/manual_contacts.json` (394 added; existing hand entries
  win). First rebuild left 2 hour rows unapplied (000048736, 000054192): the pre-existing
  hand entries won wholesale, including their old "no hours" shape. Fixed by merging
  field-wise for the 4 hand entries (their phone/website untouched); rebuilt again.
- 2026-11-26: Verified after rebuild: rows 662 (unchanged), phone 324→432,
  website 120→268, hours 1→201; per-id check found no lost phone/website and 0 unapplied
  `final.json` values; spot checks show `src: "manual"`. Checks: `node --test` 0 fail,
  `python3 -m unittest` 39 OK, budget OK (stations.json 39 317 B gzipped of 81 920).
  Served on :8000; `stations.json` serves with the new counts.
