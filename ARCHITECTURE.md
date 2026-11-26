# Architecture: Stacje demontażu pojazdów

## Purpose

A static directory and map of authorised vehicle dismantling stations
(*stacje demontażu pojazdów*) in Poland, built from the official BDO register. A
visitor, usually on a phone, wants to legally scrap a car near them: they search, set
a location, see the nearest stations sorted by distance, and call or navigate to one.
The UI is Polish; code, comments and docs are English.

## Replaces

- **Replaces:** the official BDO register search (rejestr-bdo.mos.gov.pl).
- **Must match:** the register's authority — every station listed is a real,
  authorised one taken from BDO.
- **Must beat:** finding a legal station nearby fast (search + location + distance),
  phone and hours in one place, light on a phone or a weak connection, and free of
  ads, paywalls and trackers.
- **Old thing can be dropped when:** phone coverage — and opening hours, if a
  permitted source is ever found — is good enough that a visitor can act without
  opening the register, **and** the site is deployed.

Decided with the user on 2026-10-14 (D-006) and revised on 2026-11-26 (D-019): opening
hours now come from the permitted-source refinement (T-0019) and the hours UI is
restored, so the register is beaten for "find one nearby, know when it is open".
Publication is still to come.

## Non-goals

- No accounts, logins or user profiles.
- No analytics, trackers or cookies of any kind.
- No user-submitted stations or edits — the content is read-only.
- No third-party data fetching in the browser. Map tiles and a single Nominatim place
  lookup are the only browser-side external requests, and both happen on an explicit
  user action.
- No ads, paid listings or sponsored placement.
- Not a marketing page: no hero, no illustrations, no decorative icons.
- No scraping of sources whose terms forbid it (Google Maps; Panorama Firm only as an
  explicitly accepted opt-in, D-008).

## Constraints

- Will be published on GitHub Pages from the `main` branch root in M5; until then it
  runs locally (`python3 -m http.server`). Every URL is relative so the site works
  under a project subpath (`/<repo>/`). No server-side code. Published at
  `https://patsh90.github.io/stacja-demontazu/` (D-020).
- Vanilla HTML/CSS/JS (ES modules). No framework, bundler, TypeScript, CSS
  preprocessor or npm runtime dependency. The only third-party library is Leaflet
  1.9.4, self-hosted in `vendor/leaflet/`.
- Size budgets, enforced by `scripts/check-budget.sh` (gzipped):
  - app shell (index.html + css + js) ≤ 20 KB — see D-004 (PROMPT.md said 15 KB);
  - `data/stations.json` ≤ 80 KB;
  - Leaflet ≤ 50 KB, loaded only when the map is shown, together with tiles.
- Zero third-party requests before the map is opened; whole initial load ≲ 100 KB.
- UI text Polish with correct diacritics; code, comments, docs and commit messages
  English.
- Never invent data: a missing field is `null` and the UI shows "brak danych".
- Data only from permitted sources.
- Python pipeline scripts use the standard library only; there is no
  `requirements.txt`. The one exception is an optional, dev-only diagnostic script that may
  drive a headless browser for screenshots (D-013); it is never part of the build or the
  shipped site.

## System overview

```
fetch_bdo.py ──► data/source/bdo-all.json ─┐
                                           │
enrich_contacts.py ─► source records + ────┤
                       data/contact_cache.json
                                           ▼
                          build_data.py ──► data/stations.json (+ report.md)
                                 ▲                    │
                    data/geocode_cache.json           ▼
                                     static frontend (index.html, css/, js/)
```

| Component | Responsibility | Talks to |
| --- | --- | --- |
| `scripts/fetch_bdo.py` | Walk every page of the BDO register search (jittered) into one JSON | BDO endpoint; writes `data/source/` |
| `scripts/enrich_contacts.py` | Fill `phone`/`website` per record; currently Panorama Firm (opt-in) → OSM, with CEIDG/REGON parked (D-012); caches each lookup and writes diagnostics | those services; writes source records + `data/contact_cache.json` + diagnostics |
| `scripts/build_data.py` | Parse `address_html`, map the voivodeship, geocode (cached), dedupe, validate → rows | Nominatim; reads both caches and manual contacts; writes `data/stations.json` + `data/report.md` |
| `scripts/manual_ui.py` | Dev-only local UI to fill missing contacts by hand | reads `stations.json`; writes `data/manual_contacts.json` |
| `js/utils.js` | Pure logic: normalise, hours, distance, filtering, `toStation` | imported by render/main |
| `js/render.js` | DOM for one station from the `<template>` | station objects |
| `js/map.js` | Lazy Leaflet load, markers, radius circle, popups | Leaflet (on demand), tiles |
| `js/main.js` | State, events, `render()`, URL state, geolocation, place search | DOM, utils, map |
| `scripts/check-budget.sh` | Fail if a gzipped shipped file exceeds its budget | filesystem |
| `tests/utils.test.js` | `node --test` tests for `utils.js` | imports utils |

## Data

Everything lives under `data/`:

| Path | Committed | Written by | Notes |
| --- | --- | --- | --- |
| `source/bdo-all.json` | yes | `fetch_bdo.py` | raw BDO export; the pipeline input (D-010) |
| `samples/bdo-sample.json` | yes | (dev) | a development sample, kept outside the build input dir (D-009) |
| `geocode_cache.json` | yes | `build_data.py` | address key → `{lat,lng,type}` or `null` |
| `contact_cache.json` | yes | `enrich_contacts.py` | record id → `{phone,website,email,src}` |
| `manual_contacts.json` | yes | `manual_ui.py` | hand-entered `id → {phone, website, hours}`; wins over scraped (D-017) |
| `stations.json` | yes (shipped) | `build_data.py` | the only data file the frontend reads |
| `report.md` | yes | `build_data.py` | per-voivodeship counts, geocoding gaps, contact coverage |
| `pf_review.md` | yes | `enrich_contacts.py` | review list of skipped/unmatched Panorama Firm cases (T-0005) |
| `pf_diagnostics/` | no (gitignored) | `enrich_contacts.py` | HTML snapshots of failed/unmatched lookups (T-0005) |
| `geo/` | — | — | PRG boundaries named in PROMPT.md; not implemented |

`data/stations.json`, version 2:

```json
{ "v": 2, "updated": "YYYY-MM-DD",
  "woj": ["dolnośląskie", "…", "zachodniopomorskie"],
  "s": [[id, lat, lng, wojIdx, name, street, postcode, city, phone, hours, src, website], …] }
```

Rows are arrays to keep the file small. `null` means unknown. `hours` is `null` or
seven strings, Monday first. `src` is one of `bdo`, `ceidg`, `osm`, `panoramafirm`,
`www`, `manual`. The contract is documented for the frontend in
`.opencode/skills/stacje-demontazu-web/references/data-contract.md`; any format change
bumps `v` and must change the pipeline, `toStation()` and that note together (T-0003).

## External dependencies

| Dependency | Used for | Notes |
| --- | --- | --- |
| Leaflet 1.9.4 | the map | self-hosted in `vendor/leaflet/`; loaded only on demand |
| OSM raster tiles | map background | loaded only after the map is shown |
| Nominatim | pipeline geocoding; browser place search | 1 request/s; descriptive User-Agent with a contact address; place search on submit only |
| BDO register search | the station list | JSON POST endpoint, paged |
| CEIDG API v3 | phone + website | needs a free bearer token |
| GUS REGON BIR1.1 | phone / email | SOAP; needs an API key |
| OSM Overpass | phone / website | matched by name near the station's coordinates |
| Panorama Firm | phone / website | **opt-in only** and the first contact source for now (D-012); its ToS forbids reuse (D-008) |

## Build, test, run

| Task | Command |
| --- | --- |
| Install dependencies | none — Python standard library + vendored Leaflet |
| Fetch BDO data | `python3 scripts/fetch_bdo.py` |
| Enrich contacts | `python3 scripts/enrich_contacts.py` (keys, see README) |
| Build data | `python3 scripts/build_data.py` |
| Fill contacts by hand | `python3 scripts/manual_ui.py --open` (dev-only; http://127.0.0.1:8770) |
| Diagnose Panorama Firm | read `data/pf_review.md`; `python3 scripts/pf_screenshot.py --url …` (dev-only) |
| Run all tests | `node --test tests/*.test.js` and `python3 -m unittest discover -s tests -p 'test_*.py'` |
| Run Python tests | `python3 -m unittest discover -s tests -p 'test_*.py'` |
| Check size budget | `bash scripts/check-budget.sh` |
| Run locally | `python3 -m http.server 8000` then http://localhost:8000 |
| Deploy (M5) | push to `main`; GitHub Pages serves the repository root |

## Conventions

- One job per file. The frontend is governed by the domain skill
  `.opencode/skills/stacje-demontazu-web/` — read its references before touching
  `index.html`, CSS or JS.
- Ticket branches, `ticket/NNNN-short-slug`, are the target; commit messages start
  with `T-NNNN:`. M1 is being landed directly on `main` by agreement (D-011), because
  the pre-existing uncommitted work had to be committed before ticket branches could
  start.
- Changes to this file, `MILESTONES.md` and the ticket ship in the same commit as the
  code they describe.
- `data/stations.json` is generated; never edit it by hand.

## Open questions

- ~~What is the GitHub Pages repository name and URL? (M5)~~
  `patsh90/stacja-demontazu` → https://patsh90.github.io/stacja-demontazu/ (2026-11-26).
- Is `v: 1` compatibility in `toStation()` still needed? Every row is `v: 2` today.

## Decision log

### D-001 (2026-10-14): Vanilla HTML/CSS/JS on GitHub Pages
- Ticket: setup
- Decision: static site, no framework or bundler; Leaflet 1.9.4 self-hosted.
- Why: the target is a phone on a weak connection; a framework and a build step add
  weight and complexity for no gain at this size.
- Rejected: SPA frameworks; loading Leaflet from a CDN (a third-party request at load).

### D-002 (2026-10-14): Data pipeline in Python 3, standard library only
- Ticket: setup
- Decision: `scripts/*.py` use only the standard library; their outputs are committed.
- Why: the data changes rarely and must be reproducible offline; dependency
  management is not worth it here.
- Rejected: third-party HTTP/geo libraries; a `requirements.txt`.

### D-003 (2026-10-14): Compact row-array data contract, `v: 2` adds `website`
- Ticket: setup
- Decision: `stations.json` stores stations as arrays; `v: 2` appends `website` at
  index 11.
- Why: array rows keep the file inside the 80 KB gzip budget.
- Rejected: one object per station (larger); one file per voivodeship (more requests).

### D-004 (2026-10-14): App-shell budget is 20 KB, not 15 KB
- Ticket: setup
- Decision: `check-budget.sh` enforces 20480 B for `index.html` + CSS + JS.
- Why: that is what the script enforces and what the code meets; the 15 KB in
  PROMPT.md was an early target.
- Rejected: holding to 15 KB, which would mean dropping features with no user benefit.

### D-005 (2026-10-14): UI Polish, code English
- Ticket: setup
- Decision: all user-facing text is Polish; code, comments, docs and commits are
  English.
- Why: the audience is Polish; the maintainers read English.
- Rejected: a bilingual UI (unneeded complexity).

### D-006 (2026-10-14): Ship without opening hours; hide the hours UI
- Ticket: T-0002
- Decision: the opening-hours features stay hidden until a permitted hours source
  exists; `hours` stays `null`.
- Why: BDO publishes no hours, no legally usable source was found, and a filter that
  silently excludes every station is misleading.
- Rejected: keeping the filters on empty data; scraping hours from prohibited sources.

### D-007 (2026-10-14): The BDO register is the sole authoritative station source
- Ticket: setup
- Decision: stations come only from the BDO register.
- Why: trustworthiness is a stated goal and the register is the legal authority.
- Rejected: scraping Google Maps or Google Places (forbidden by their terms).

### D-008 (2026-10-14): Contact enrichment order; Panorama Firm opt-in only
- Ticket: setup
- Decision: `phone`/`website` come from CEIDG → REGON → Panorama Firm (behind a flag)
  → OSM, cached per record; unknown stays `null`.
- Why: the official registers are permissible and richest; Panorama Firm exposes the
  data but its regulamin forbids reuse, so it is off by default and enabling it is an
  accepted risk.
- Rejected: Panorama Firm by default; guessing or inventing values.

### D-009 (2026-10-14): Only production inputs in `data/source/`; dev samples live elsewhere
- Ticket: T-0001
- Decision: the build reads production inputs only; development samples move out of
  `data/source/`.
- Why: `bdo-sample.json` (10 records) is currently merged into the real build, which
  inflates the read count to 852 and relies on dedupe to hide it.
- Rejected: leaving the sample in place and relying on naming discipline.

### D-010 (2026-10-14): Commit the raw BDO export for a reproducible offline build
- Ticket: T-0004
- Decision: `data/source/bdo-all.json` is committed.
- Why: the build must be reproducible without network access; the file is the pipeline
  input and changes rarely.
- Rejected: re-fetching on every build (network-dependent, not reproducible).

### D-011 (2026-10-14): Land M1 on `main`, not on ticket branches
- Ticket: setup
- Decision: M1 work goes directly to `main`; ticket branches are deferred.
- Why: the repository already carried a large body of uncommitted work that had to be
  committed before one-branch-per-ticket could start cleanly.
- Rejected: retroactively splitting the existing work into ticket branches (churn for
  no gain at this stage).

### D-012 (2026-10-14): Panorama Firm is the first contact source; CEIDG/REGON parked
- Ticket: M2 (T-0005…T-0008)
- Decision: `phone`/`website` are filled from Panorama Firm (opt-in) → OSM for now;
  CEIDG/REGON are not used until a token/key is available.
- Why: there is no CEIDG token yet, and Panorama Firm has broad contact coverage.
- Rejected: waiting for the token; relying on OSM alone (thin coverage).

### D-013 (2026-10-14): Diagnostics are HTML snapshots; screenshots are dev-only
- Ticket: T-0005
- Decision: the pipeline saves the search and listing HTML for every failed or unmatched
  lookup (standard library) plus a committed review file; an optional dev-only script may
  render PNG screenshots with a headless browser.
- Why: Panorama Firm pages are server-rendered, so saved HTML is enough to diagnose a
  match, and this keeps the pipeline dependency-free. Screenshots are a convenience and
  must not become a build dependency.
- Rejected: making a headless browser a required dependency.

### D-014 (2026-10-14): Never guess an ambiguous match
- Ticket: T-0007
- Decision: a record is merged only from a single, confidently matched listing; a tie or
  ambiguity leaves `phone`/`website` null and is logged for review.
- Why: a wrong phone number is worse than a missing one; the point is trustworthy data.
- Rejected: accepting the best-scoring candidate above a threshold.

### D-015 (2026-10-14): Retry through the Panorama Firm challenge; no cookies, no browser
- Ticket: T-0009, T-0006
- Decision: the anti-bot challenge page is detected and retried like a transient error
  (≈3–4 attempts, 1–3 s jittered), as are HTTP 5xx responses; the client keeps no cookies and
  uses the descriptive User-Agent. If every attempt fails, the case is logged as `blocked`
  (challenge) or `fetch error` (HTTP).
- Why: the T-0009 spike showed the challenge is largely IP-reputation based — ~50% per request
  on a flagged IP but ~100% on a clean IP, where a 500 was the only failure. A few retries
  cover both without leaving the standard library.
- Rejected: keeping cookies (no measured benefit — 0/6 on the flagged IP, 6/6 on the clean
  one), a browser-like UA (no improvement), and a headless browser for fetching (unnecessary
  dependency).

### D-016 (2026-10-15): Fill contact gaps from OSM, marked once per record
- Ticket: T-0011
- Decision: a `--fill-osm` pass tries OpenStreetMap once for every record whose cache entry
  lacks a phone and a website, records an `_osm_checked` marker, and never re-queries Panorama
  Firm. OSM hits are merged with `src: "osm"`.
- Why: after the Panorama Firm run 340 of 662 stations still had no phone, and OSM is the only
  remaining permitted, key-free source. The marker keeps repeat runs cheap.
- Rejected: re-querying Panorama Firm for the gaps (expensive, and already exhausted); leaving
  the gaps untried.

### D-018 (2026-10-27): Official registers are filled by their own pass, keyed once per NIP
- Ticket: T-0018
- Decision: a `--fill-registers` run queries CEIDG then REGON for every record that still has
  no contact, marks it `_reg_checked`, and never re-queries Panorama Firm or OSM. REGON reuses a
  single BIR1.1 session for the whole run.
- Why: the cache short-circuits the main loop, so without a dedicated pass a CEIDG token would be
  ignored; and a login per NIP would hammer REGON.
- Rejected: wiping the cache to re-run everything (re-queries Panorama Firm); one REGON session
  per NIP (wasteful).

### D-017 (2026-10-15): Manual contacts live in their own file and win over scraped ones
- Ticket: T-0013
- Decision: hand-entered phone/website/opening-hours are kept in `data/manual_contacts.json`
  (id -> {phone, website, hours}), applied by `build_data.py --manual` with priority over
  scraped values and `src: "manual"`. A dev-only tool (`scripts/manual_ui.py`) writes that file.
- Why: some stations are on no permitted source; a human can fill them, and keeping manual
  values separate makes them auditable and trivially reversible, and avoids a scraper re-run
  overwriting them.
- Rejected: writing manual values straight into the scraped cache (hard to tell apart);
  editing `stations.json` by hand (it is generated).

### D-019 (2026-11-26): Restore the opening-hours UI on refinement-sourced hours
- Ticket: T-0020
- Decision: the hours features hidden by D-006 come back — the "Otwarte teraz" and
  "Otwarte w [dzień]" filters, the open/closed badge and the per-station hours table.
  The hours come from the external refinement hand-back (`final.json` → manual contacts,
  T-0019), whose brief (`export_agent/README.md`) permitted only CEIDG, REGON, OSM and
  the firms' own websites.
- Why: 201 of 662 stations now carry real hours from permitted sources, so the UI no
  longer shows controls that match nothing; the user reviewed the hand-back and chose
  to restore the UI now.
- Rejected: waiting until every station has hours (the data serves visitors now);
  sourcing hours from forbidden directories (unchanged); per-entry provenance marks in
  the data (the data contract has no field for it; the hand-back is trusted as manual).
- Replaces: D-006 (the hiding is lifted; its never-invent-data rule stands).

### D-020 (2026-11-26): Publish with branch-based GitHub Pages, no CI
- Ticket: T-0021
- Decision: the site deploys from the `main` branch root of the public repository
  `patsh90/stacja-demontazu` (Pages "deploy from a branch", `/` path); a `.nojekyll`
  file disables Jekyll processing. No GitHub Actions workflow.
- Why: the site is a static root with no build step, so the branch source is one
  setting and zero moving parts; every push to `main` redeploys. A public repository is
  required for free Pages.
- Rejected: a Pages Actions workflow (a CI file to maintain for a build that does not
  exist); a private repository (Pages needs a paid plan); a custom domain (nobody asked).
