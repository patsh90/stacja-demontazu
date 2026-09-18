# Stacje demontażu pojazdów

Static directory and map of authorized vehicle dismantling stations in Poland.
Plain HTML/CSS/JS, no frameworks, no build step. UI text is Polish; code and docs are English.

Live site: GitHub Pages from the `main` branch root (works under `/<repo-name>/`, all URLs relative).

## Structure

```
index.html          page structure: header, filters, results, map pane, station <template>
css/style.css       all styles, tokens at the top, mobile-first, one desktop breakpoint (900px)
js/utils.js         pure functions: search, filters, hours, distance, formatting (no DOM)
js/render.js        builds the DOM for one station from the <template>
js/map.js           lazy Leaflet loading, markers, radius circle, popups
js/main.js          state, events, render(), URL state, geolocation, place search
tests/utils.test.js tests for utils.js (node --test)
data/stations.json  the data (compact rows; see PROMPT.md for the contract)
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
  "v": 1,
  "updated": "YYYY-MM-DD",
  "woj": ["dolnośląskie", "…", "zachodniopomorskie"],
  "s": [[id, lat, lng, wojIdx, name, street, postcode, city, phone, hours, src], …]
}
```

- `lat`/`lng` rounded to 5 decimals; `wojIdx` indexes into `woj`.
- `phone`: digits with optional leading `+48`, or `null`.
- `hours`: `null` or 7 strings, Monday..Sunday (`""` = closed,
  `"0800-1600"` = one range, `"0800-1200,1300-1600"` = several ranges).
- `src`: source code (`bdo`, `www`, `manual`).
- `null` always means unknown; the UI shows "brak danych". Never invent data.

## Build data from BDO register exports

Drop the raw JSON exports into `data/source/` (each is a paginated BDO API
response with an `items` array, or a bare array) and run:

```bash
python3 scripts/build_data.py
```

The script:

1. Parses each `address_html` into street/postcode/city/voivodeship.
2. Maps the voivodeship text onto the canonical 16-name list.
3. Geocodes each unique address via Nominatim (1 request/s, per its usage
   policy) and caches every result in `data/geocode_cache.json` (committed,
   so re-runs are offline).
4. Dedupes by name + address, validates, and writes `data/stations.json` plus
   `data/report.md` (geocoding failures, low-precision hits, invalid postcodes).

Options:

```bash
python3 scripts/build_data.py --no-geocode   # offline: use the cache only
python3 scripts/build_data.py --user-agent "app/0.1 (you@example.com)"  # required by Nominatim
```

Per-record fields `phone`, `hours` (7 strings, Monday..Sunday) and `src` are
optional in the source JSON and pass through when present; otherwise they are
`null` / `"bdo"`.

## Deploy

Push to `main`; GitHub Pages serves the repository root. Because the site can live
under a project subpath, all asset and data URLs are relative (`data/stations.json`,
`vendor/leaflet/…`, `css/style.css`, `js/main.js`).