# Stacje demontażu pojazdów

Static directory and map of authorized vehicle dismantling stations in Poland.
Plain HTML/CSS/JS, no frameworks, no build step. UI text is Polish; code and docs are English.

Live site: https://patsh90.github.io/stacja-demontazu/ — GitHub Pages from the `main`
branch root (all URLs relative, so it works under the `/<repo-name>/` subpath).

## Structure

```
index.html          page structure: header, filters, results, map pane, station <template>
css/style.css       all styles, tokens at the top, mobile-first, one desktop breakpoint (900px)
js/utils.js         pure functions: search, filters, hours, distance, formatting (no DOM)
js/render.js        builds the DOM for one station from the <template>
js/map.js           lazy Leaflet loading, markers, radius circle, popups
js/main.js          state, events, render(), URL state, geolocation, place search
tests/utils.test.js tests for utils.js (node --test)
data/stations.json  the data (compact rows; see ARCHITECTURE.md and the frontend contract note)
data/source/*.json  raw BDO register exports (build input; production data only)
data/samples/*.json development samples, never read by the build
scripts/fetch_bdo.py     download all pages of the BDO register
scripts/enrich_contacts.py  add phone + website from CEIDG / REGON / OSM
scripts/build_data.py    raw exports -> data/stations.json
vendor/leaflet/     Leaflet 1.9.4, self-hosted
scripts/check-budget.sh  gzipped size budget check
```

## Run locally

```bash
python3 -m http.server 8000
# open http://localhost:8000
```

ES modules do not work from `file://`, so always use a server.

## Checks

```bash
node --test tests/*.test.js
bash scripts/check-budget.sh
```

Both must pass before committing.

## Data

`data/stations.json` is the single source of display data. Format:

```json
{
  "v": 2,
  "updated": "YYYY-MM-DD",
  "woj": ["dolnośląskie", "…", "zachodniopomorskie"],
  "s": [[id, lat, lng, wojIdx, name, street, postcode, city, phone, hours, src, website], …]
}
```

- `lat`/`lng` rounded to 5 decimals; `wojIdx` indexes into `woj`.
- `phone`: digits with optional leading `+48`, or `null`.
- `hours`: `null` or 7 strings, Monday..Sunday (`""` = closed,
  `"0800-1600"` = one range, `"0800-1200,1300-1600"` = several ranges).
- `src`: source code (`bdo`, `ceidg`, `osm`, `panoramafirm`, `www`, `manual`).
- `website`: http(s) URL, or `null` (added in `v: 2`; absent rows are treated as `null`).
- `null` always means unknown; the UI shows "brak danych". Never invent data.

## Get the data from the BDO register

```bash
python3 scripts/fetch_bdo.py          # 17 pages -> data/source/bdo-all.json (jittered)
```

## Enrich with phone + website

The BDO register publishes name, NIP and address only. `enrich_contacts.py` joins
in phone and website, keyed by NIP / record, tried in order CEIDG -> REGON ->
Panorama Firm -> OSM, and caches every lookup in `data/contact_cache.json`
(committed):

```bash
export CEIDG_TOKEN=...   # free token, dane.biznes.gov.pl (richest for phone/www)
export REGON_KEY=...     # free API key, api.stat.gov.pl (phone/email sometimes)
python3 scripts/enrich_contacts.py           # CEIDG/REGON if keys set, plus OSM
python3 scripts/enrich_contacts.py --limit 20 --no-osm   # quick test
```

Values are written back into the source records as `phone` / `website`; unknown
values stay absent. Manually set fields always win.

> **Panorama Firm (opt-in, `--panoramafirm`):** it exposes phone + website and is
> crawlable, but its regulamin (WeNet) forbids reusing the data, so bulk extraction
> may breach their terms and database rights. Disabled by default; use only if you
> accept that risk.

While `--panoramafirm` runs, every lookup that fails, finds no candidate, or is
ambiguous saves the page HTML under `data/pf_diagnostics/<id>/` (gitignored) and adds a
row to `data/pf_review.md` (committed). `--no-diagnostics` turns both off.
`scripts/pf_screenshot.py` is a dev-only helper that renders one of those pages (or a URL
from the review file) to a PNG with a headless Chrome/Chromium; the pipeline never uses it.
Requests retry the site's occasional anti-bot challenge and transient HTTP errors (a few
jittered attempts), so a lookup only fails after several tries.

### Fill gaps from the official registers

Records that still have no contact are filled from CEIDG and REGON (both keyed by NIP, which
every record has):

```bash
export CEIDG_TOKEN=...   # free token: dane.biznes.gov.pl/api
export REGON_KEY=...     # free key:  api.stat.gov.pl (usługa BIR1.1)
uv run --no-project python3 scripts/enrich_contacts.py --fill-registers
uv run --no-project python3 scripts/build_data.py --no-geocode
```

`--fill-registers` touches only records with no phone and no website, marks them
`_reg_checked`, and never re-queries Panorama Firm or OSM.

## Fill contacts by hand

Some stations are on no permitted source. Fill them by hand in a small local tool:

```bash
python3 scripts/manual_ui.py --open     # http://127.0.0.1:8770
```

It lists the stations with a status, hides the rows you have already finished, and writes
`data/manual_contacts.json`. Per station you can supply a **phone**, a **website**, and the
**opening hours** (seven fields, Monday–Sunday: `8-16`, `8:00-16:00`, `8-12,13-16`, `24h`,
`nieczynne`; an empty day means closed; **"Uzupełnij pn–pt"** fills Monday–Friday at once).
Filters: without phone, without website, without
either, **without hours**, with hours, all, done — plus a name/city search.
`build_data.py` merges the file automatically (`--manual`); manual values win over scraped
ones and are marked `src: "manual"`.

## Build data from BDO register exports

With raw exports in `data/source/` (each a paginated BDO response with an `items`
array, or a bare array) and enrichment done, run:

```bash
python3 scripts/build_data.py
```

The script:

1. Parses each `address_html` into street/postcode/city/voivodeship.
2. Maps the voivodeship text onto the canonical 16-name list.
3. Geocodes each unique address via Nominatim (1 request/s, per its usage
   policy) and caches every result in `data/geocode_cache.json` (committed,
   so re-runs are offline). Shows a progress bar with ETA.
4. Merges phone/website from `data/contact_cache.json` (if present).
5. Dedupes by name + address, validates, and writes `data/stations.json` plus
   `data/report.md` (geocoding failures, low-precision hits, invalid postcodes).

Options:

```bash
python3 scripts/build_data.py --no-geocode   # offline: use the cache only
python3 scripts/build_data.py --contacts data/contact_cache.json
python3 scripts/build_data.py --user-agent "app/0.1 (you@example.com)"  # required by Nominatim
```

Per-record fields `phone`, `website`, `hours` (7 strings, Monday..Sunday) and
`src` are optional in the source JSON and pass through when present; otherwise
they are `null` / `"bdo"`.

## Deploy

The site is published on GitHub Pages from the `main` branch root:
**https://patsh90.github.io/stacja-demontazu/**

How it is set up (GitHub CLI, authenticated as `patsh90`):

```bash
gh repo create stacja-demontazu --public --source=. --remote=origin --push
gh api -X POST repos/patsh90/stacja-demontazu/pages \
    -f "source[branch]=main" -f "source[path]=/"
```

The repository carries a `.nojekyll` so Pages serves the files as-is. Because the site
lives under the `/<repo-name>/` subpath, all asset and data URLs are relative
(`data/stations.json`, `vendor/leaflet/…`, `css/style.css`, `js/main.js`). A push to
`main` redeploys automatically.