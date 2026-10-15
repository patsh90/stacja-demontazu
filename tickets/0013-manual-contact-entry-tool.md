# T-0013: Manual contact-entry tool

- **Status:** done
- **Type:** feature
- **Milestone:** M2
- **Created:** 2026-10-15
- **Depends on:** T-0008
- **Architecture impact:** New dev-only component; Data (`data/manual_contacts.json`); records D-017

## Why

340 of 662 stations have no phone and 546 no website. Some of those are simply not on
Panorama Firm or OSM, and the remaining sources are risky (Google). The fastest safe way to
lift coverage is for a person to look a station up and type the phone/website by hand — but
only if the work is easy to grind through.

This ticket adds a small local tool for exactly that: it lists the stations from
`data/stations.json` with number, name and address plus a status, lets you type a phone and a
website, shows how much is left, and hides the rows you have already finished.

## Acceptance criteria

- [x] `python3 scripts/manual_ui.py` serves a page on `http://127.0.0.1:8770` (stdlib only).
- [x] The page shows, per station: the id, name, full address, a status (phone/website known),
      and inputs for phone and website; it shows totals (done / with phone / with website).
- [x] Rows that already have a phone and a website are hidden by default, with filters for
      "without phone", "without website", "without either", "all" and a name/city search.
- [x] Saving a row writes `data/manual_contacts.json`; reloading the page shows it.
- [x] `build_data.py --manual data/manual_contacts.json` applies manual values with priority
      over scraped ones and marks those rows `src: "manual"`.
- [x] The tool does not touch `data/stations.json` or the shipped site; the budget check is
      unaffected.
- [x] `python3 -m unittest` and `node --test tests/*.test.js` pass.

## Out of scope

- Scraping, the Google spike (T-0012), and opening hours.
- Any server in the shipped site.

## Approach

A single stdlib file `scripts/manual_ui.py` that embeds the page and exposes a tiny JSON API
(`GET /api/items`, `POST /api/contact`). Manual values live in `data/manual_contacts.json`
(id -> {phone, website}). Extend `build_data.py` with `--manual` and merge manual > scraped.

**Test-driven:** partly — the merge priority in `build_data.py` is pure and tested; the HTTP
handler is verified by starting the server and calling the API.

## Test plan

- Start the server; `GET /api/items` returns the 662 rows with statuses; `POST /api/contact`
  writes the file; `build_data.py --manual` shows the value with `src: "manual"`.
- Unit tests for the manual-over-scraped priority.

## Log

2026-10-15: Built `scripts/manual_ui.py` (stdlib server + embedded page: `GET /api/items`,
`POST /api/contact`) and wired `build_data.py --manual` with manual > scraped priority (+4
tests, 29 total). Verified: the API returns the 662 stations with statuses; a POST writes
`data/manual_contacts.json`; a rebuild shows the row with `src: "manual"` and removing the file
reverts it. The tool is not a shipped file, so the budget check is unaffected.
