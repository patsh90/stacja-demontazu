# Project: Map & directory of authorized vehicle dismantling stations in Poland (GitHub Pages)

> **Superseded brief (2026-10-14).** This is the original specification. The
> implemented contract is **`v: 2`**, documented in `ARCHITECTURE.md` and
> `.opencode/skills/stacje-demontazu-web/references/data-contract.md`. Where this
> document differs from the code, the code wins: the input is **BDO register JSON**
> (not CSV), the app-shell budget is **20 KB** (ARCHITECTURE.md D-004), URLs are
> **relative** (not `/data/…`), and the PRG point-in-polygon voivodeship step and a
> `requirements.txt` are not used.

## Goal
Static site hosted on GitHub Pages listing authorized vehicle dismantling stations
(stacje demontażu pojazdów) in Poland. Users can:
- search by name, city, address, or phone
- filter by voivodeship and by opening hours ("open now", "open on <weekday>")
- use their location (browser geolocation, or clicking the map, or typing a city/postcode)
  plus a radius (10/25/50/100 km) to see the nearest stations sorted by distance
- browse a list grouped by voivodeship (alphabetical, Polish collation), each group
  listing stations alphabetically with: name, address, phone, opening hours
- see stations on a map (Leaflet + raster tiles)

UI language: Polish. Code, comments, and docs: English.

## Hard constraints (priority: minimal user download and CPU)
- No frontend framework, no bundler, no npm runtime dependencies. Vanilla HTML/CSS/JS
  (ES modules OK). The only third-party library is Leaflet 1.9.x, SELF-HOSTED in /vendor.
- Performance budget (transfer sizes, gzipped, as served by GitHub Pages):
  - index.html + CSS + app JS: ≤ 15 KB (superseded: the enforced limit is 20 KB — ARCHITECTURE.md D-004)
  - stations.json: ≤ 80 KB for ~1,500 records (if it exceeds this, stop and report
    before splitting the file)
  - Initial load before the map is shown: ≤ 100 KB total, zero third-party requests
  - Leaflet (~45 KB) and tiles load ONLY when the map container becomes visible
    (IntersectionObserver) or on explicit user action
- Lighthouse mobile performance ≥ 95; the list must render and be usable with the map
  never loaded.
- Everything must work from a static host with no server-side code.

## Data contract (shared by both work packages)
File: data/stations.json (relative URL), minified:
{
  "v": 2,
  "updated": "YYYY-MM-DD",
  "woj": ["dolnośląskie","kujawsko-pomorskie","lubelskie","lubuskie","łódzkie",
          "małopolskie","mazowieckie","opolskie","podkarpackie","podlaskie","pomorskie",
          "śląskie","świętokrzyskie","warmińsko-mazurskie","wielkopolskie",
          "zachodniopomorskie"],
  "s": [[id, lat, lng, wojIdx, name, street, postcode, city, phone, hours, src, website], ...]
}
- lat/lng: numbers rounded to 5 decimals.
- wojIdx: index into "woj".
- phone: string of digits with optional leading "+48", or null.
- hours: null if unknown; otherwise an array of 7 strings, Monday..Sunday.
  "" = closed that day; "0800-1600" = one range; "0800-1200,1300-1600" = several ranges.
- src: short code of the data source for the record ("bdo", "ceidg", "osm", "panoramafirm", "www", "manual").
- website: http(s) URL string, or null (added in v2, index 11).
- Keep null (not empty string) for unknown values. The UI shows "brak danych" for these.

---

## Work package A: data pipeline (Python 3, run offline, outputs committed to the repo)

Input (as implemented): JSON exports from the BDO register in `data/source/`, written
by `scripts/fetch_bdo.py`. Each record carries name, registration_number,
address_html and optionally phone/website/hours/src. (The original brief assumed CSV
columns: name, street, postcode, city, voivodeship, phone, hours_text, src.)

Steps:
1. Normalize: trim whitespace, unify quotes, normalize postcodes to "NN-NNN", phone to
   digits (keep +48 prefix if present), dedupe (same name + same address).
2. Geocode addresses → lat/lng.
   - Use Nominatim (countrycodes=pl, max 1 request/second, custom User-Agent with a
     contact address, per its usage policy). Optionally try GUGiK's geocoding service
     first for better Polish address matching.
   - Cache every result in /data/geocode_cache.json (committed) keyed by the normalized
     address, so re-runs never re-query known addresses.
   - Flag low-precision results (matched only to locality/village level) in the report.
3. Assign the voivodeship by point-in-polygon against voivodeship boundaries (PRG data
   from GUGiK, simplified GeoJSON, kept in /data/geo/, not shipped to users). If the
   source CSV has a voivodeship and it disagrees with the geometry, flag it; do not
   silently overwrite.
4. Parse hours_text into the 7-day structure. Handle common Polish formats
   ("pn-pt 8-16, sob 8-13", "poniedziałek–piątek 8:00–16:00", "nd nieczynne").
   If parsing is ambiguous, set hours=null and log the raw text to the report.
   Never guess hours.
5. Validate: coordinates inside the Poland bounding box (lat 49.0–54.9, lng 14.1–24.2),
   no duplicate ids, valid postcodes, and the size budget for the output.
6. Output /data/stations.json (per the contract) and /data/report.md listing: record
   count per voivodeship, geocoding failures, low-precision geocodes, voivodeship
   mismatches, unparsed hours, missing phones.

Rules:
- Do NOT scrape Google Maps or any source whose terms forbid it. If a data field isn't
  available from permitted sources, leave it null.
- Stable ids: derive each id from the source register identifier if one exists;
  otherwise use a hash of the normalized name + address.
- Provide `python3 scripts/build_data.py` as the single entry point (superseded: no
  `requirements.txt`, no shapely — the scripts use the standard library only, and
  voivodeship comes from the BDO record, not point-in-polygon — ARCHITECTURE.md
  D-002).

---

## Work package B: frontend

Files: index.html, /css/style.css, /js/app.js (plus small modules if clearer),
/vendor/leaflet/*, /data/stations.json. Optional: /sw.js.

Features:
1. Layout: search bar and filters at the top; results below. The map is in a section
   that lazy-loads Leaflet on visibility or on tapping "Pokaż mapę". Desktop: list and
   map side by side. Mobile: list first, map collapsible.
2. Search: one text input matching name, city, street, and postcode; a digits-only query
   also matches phone. Case-insensitive and diacritic-insensitive (map ą→a, ć→c, ę→e,
   ł→l, ń→n, ó→o, ś→s, ź/ż→z). Precompute a normalized search string per record once at
   load time. Debounce input by about 150 ms.
3. Filters: voivodeship select (all / one of 16); "Otwarte teraz"; "Otwarte w: [dzień]";
   radius select (10/25/50/100 km, active only when a location is set). Records with
   hours=null are excluded by the hour filters, and the UI states how many were
   excluded for lack of data.
4. Location: "Moja lokalizacja" button (navigator.geolocation, with clear error
   messages); clicking the map sets the location; a city/postcode text field geocoded
   via Nominatim ON SUBMIT ONLY (no autocomplete; Nominatim's policy forbids it),
   restricted to countrycodes=pl.
5. Results display:
   - No location set: <details> groups per voivodeship in the order of "woj", each with a
     count in its <summary>, stations sorted by name using localeCompare(..., 'pl').
     Build each group's list items lazily on first open. When a search or filter is
     active, auto-open groups with matches and hide empty groups.
   - Location set: a "Najbliższe" list at the top, flat and sorted by distance (haversine,
     km with one decimal), within the radius; the voivodeship groups below still show
     only the filtered results.
   - Each entry shows: name, full address, phone as a tel: link, hours (the full week,
     with today highlighted, plus an "Otwarte teraz / Zamknięte" badge), a navigation
     link (https://www.google.com/maps/dir/?api=1&destination=lat,lng), and the distance
     when a location is set.
6. "Open now" logic is computed in Europe/Warsaw time using Intl.DateTimeFormat,
   regardless of the user's timezone. Handle multi-range days.
7. Map: Leaflet with preferCanvas:true, circleMarker per visible (filtered) record,
   popups built with textContent (no innerHTML from data), a radius circle when a
   location is set, maxBounds covering Poland, minZoom 6, detectRetina off. The tile
   URL and attribution live in one config constant (default: OSM
   tile.openstreetmap.org, with proper attribution). Map markers and the list are driven
   by the same filtered result set.
8. URL state: q, woj, r, open, day, and lat/lng stored in the query string via
   history.replaceState; the page restores state on load.
9. Security: never insert data strings with innerHTML; use textContent or escape them.
10. Accessibility: labels on all inputs, keyboard-usable, visible focus, sufficient
    contrast, an aria-live region announcing the result count.
11. Footer: data date from "updated", data sources, OSM attribution, and a note that
    the data may be out of date with a link to the official register.
12. Optional, last: sw.js with stale-while-revalidate for the app shell and
    stations.json, plus a visible "data updated" indicator.

Tests: pure functions (haversine, diacritic normalization, hours parsing/open-now
including multi-range days and closed days, search matching) in /tests, runnable with
`node --test`, no dependencies.

---

## Acceptance criteria
- Deployed to GitHub Pages from the main branch root; works at a project-page subpath
  (all URLs relative).
- The budget is verified: report actual gzipped sizes of each file.
- With the map never opened: no requests to Leaflet or tile servers (check the network
  log).
- The search "lodz" finds stations in Łódź; the search "600" matches phones containing
  600.
- "Otwarte teraz" is correct across a midnight boundary and on Sunday.
- Works on current Chrome, Firefox, Safari (iOS), and Chrome Android.
- README: how to add or update source data, run the pipeline, and deploy.

## Working rules for the agent
- If the source data lacks a field, leave it null and report it; never invent data.
- If a constraint cannot be met (e.g. data > 80 KB gz), stop and report with options
  rather than working around it silently.
- Keep commits small, one per logical step.
