# Milestones: Stacje demontażu pojazdów

**Current milestone:** M1

## M1: The local directory is correct and honest

- **Goal:** a site run locally (`python3 -m http.server 8000`) lists every BDO station
  from the production input, with real contacts wherever the enrichment cache has
  them, and shows no data it does not have (no "open now" over empty hours).
- **Makes obsolete:** opening the BDO register search just to find a station and see
  it on a map — the register is beaten for "find one nearby". Contacts, hours and
  publication are still to come.
- **Riskiest assumption tested:** that the pipeline, the written contract and the
  frontend can be made to agree, and that the numbers we ship are the real ones.
- **Out of scope:** filling phone/website coverage (M2); sourcing opening hours (M3);
  automating refreshes (M4); publishing on GitHub Pages (M5). Nothing is deployed
  until M5 — we test locally until the feature set is complete.

**Exit criteria**

- [x] Run locally, the site renders the production data, and `data/report.md` is built
      from the production input only: "Records read" equals the item count of
      `data/source/bdo-all.json` (842), with no `bdo-sample.json` records merged in.
- [x] `node --test tests/*.test.js` passes and `bash scripts/check-budget.sh` reports
      "OK: all budgets met".
- [x] The opening-hours filters and the "open now" badge are gone or hidden, so the UI
      makes no claim the data cannot support.
- [x] The written contract (`PROMPT.md`, `README.md`, the skill's
      `references/data-contract.md`) matches the implemented `v: 2` format and the
      20 KB app-shell budget.

**Tickets**

- [x] T-0001: Keep development samples out of the production build
- [x] T-0002: Hide the opening-hours features until a permitted source exists
- [x] T-0003: Reconcile the data contract across pipeline, frontend and docs
- [x] T-0004: Land the BDO fetch + contact-enrichment pipeline

## M2: Contacts are as good as permitted sources allow

- **Goal:** most stations show a phone and, where one exists, a website, all from
  permitted sources.
- **Makes obsolete:** opening the register or another directory just to find a phone
  number.
- **Riskiest assumption tested:** that CEIDG/REGON/OSM can fill a meaningful share of
  ~660 stations.
- **Exit criteria:** a full enrichment run with CEIDG/REGON keys;
  `data/contact_cache.json` committed; `data/report.md` states phone and website
  coverage; a recorded decision on Panorama Firm (licence, manual for priority
  stations, or drop).

**Tickets**

<!-- Drafted when M1 is finished. -->

## M3: The opening-hours question is closed

- **Goal:** either the "open now" / "open on day" features work on real, permitted
  data, or the hours code and UI are removed for good.
- **Riskiest assumption tested:** that a permitted opening-hours source exists at all.
- **Exit criteria:** the decision is recorded; the app carries no dead hours UI.

**Tickets**

<!-- Drafted when M2 is finished. -->

## M4: The data stays fresh

- **Goal:** refreshing the directory is one documented command and the site shows how
  current its data is.
- **Exit criteria:** a refresh is documented end to end; the site displays the data
  date; a refresh cadence is agreed.

**Tickets**

<!-- Drafted when M3 is finished. -->

## M5: Published on GitHub Pages

- **Goal:** the finished site is live on GitHub Pages under the repository subpath,
  with every URL relative.
- **Makes obsolete:** running the project locally — anyone can use it.
- **Riskiest assumption tested:** that everything works from a static subpath with no
  server, and that the shipped data is the real data.
- **Exit criteria:** the site is reachable at `https://<user>.github.io/<repo>/`; the
  list renders and the map loads on demand with no 404s under the subpath; with the map
  never opened there is no request to `leaflet.js` or a tile server; README records the
  URL; the local checklist passes at 360/390/768/1280 px in light and dark.

**Tickets**

<!-- Drafted when M4 is finished. -->

## Parking lot

- Ask Panorama Firm (WeNet) for a data licence (2026-10-14)
- Geocode the ~170 skipped addresses and improve geocoding accuracy (2026-10-14)
- GUGiK geocoding as a Nominatim fallback for Polish addresses (2026-10-14)
- PRG point-in-polygon voivodeship assignment (2026-10-14)
- Service worker for an offline app shell (2026-10-14)
- Commit `data/source/bdo-all.json` for a reproducible offline build (2026-10-14)

## Dropped

- Google Maps / Google Places scraping: forbidden by their terms and by the project's
  non-goals (2026-10-14)
