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

The full data is produced by a separate Python pipeline (geocoding, voivodeship
assignment, validation). Until that pipeline is in place, `data/stations.json`
contains the sample records from the starter for development only. To add real
records, edit `data/stations.json` following the contract above, keep `null` for
unknown fields, and update `updated`.

## Deploy

Push to `main`; GitHub Pages serves the repository root. Because the site can live
under a project subpath, all asset and data URLs are relative (`data/stations.json`,
`vendor/leaflet/…`, `css/style.css`, `js/main.js`).