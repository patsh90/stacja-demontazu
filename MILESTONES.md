# Milestones: Stacje demontażu pojazdów

**Current milestone:** M2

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

## M2: Contacts as good as permitted sources allow

- **Goal:** the Panorama Firm source finds the right listing for each station, fetches it
  politely, explains every failure with evidence, and fills phone/website for as much of
  the register as it reliably can; then widen coverage from other permitted sources (OSM
  now; CEIDG/REGON when a token/key exists).
- **Makes obsolete:** opening a directory by hand to find a station's phone.
- **Riskiest assumption tested:** that BDO names and addresses can be matched to Panorama
  Firm listings reliably enough to put the numbers in the data (user-accepted ToS risk,
  D-008).
- **Out of scope:** CEIDG/REGON until a token/key exists (D-012); the frontend changes only
  by rebuilding from the new contact cache.

**Exit criteria**

- [x] Every failed or unmatched lookup leaves an HTML snapshot and one row in the review
      file.
- [x] A labelled sample of hard records (rural "village + number", shared premises, long
      legal names, diacritics) matches correctly and produces no wrong phone/website.
- [x] Runs show jitter between requests and retries with backoff on errors.
- [x] `data/contact_cache.json` is committed and `data/report.md` states phone and website
      coverage from Panorama Firm.
- [x] `node --test tests/*.test.js` passes and the budget check is unchanged.
- [ ] Every station without a Panorama Firm contact has been tried against OSM
      (`_osm_checked` in the cache), and the run reports coverage before/after.

**Tickets**

- [x] T-0009: Spike the Panorama Firm anti-bot challenge (informs T-0006)
- [x] T-0005: Save a diagnostic snapshot for every failed or unmatched lookup
- [x] T-0006: Make Panorama Firm requests resilient (jitter and retries)
- [x] T-0007: Match BDO records to the right Panorama Firm listing
- [x] T-0008: Run Panorama Firm across the register and commit the contact cache
- [ ] T-0011: Fill missing contacts from OpenStreetMap
- [ ] T-0012: Spike Google Places on the hardest addresses
- [x] T-0013: Manual contact-entry tool
- [x] T-0014: Manual hours entry and hours filter
- [x] T-0015: Prefill weekday hours in the manual tool
- [x] T-0016: Open a Google search from the firm name
- [x] T-0017: Export the dataset for external refinement
- [ ] T-0018: Fill missing contacts from CEIDG and REGON (code ready; run pending a token)
- [x] T-0019: Import the refined contacts (final.json) into the shipped data

## M3: The opening-hours question is closed

- **Goal:** either the "open now" / "open on day" features work on real, permitted
  data, or the hours code and UI are removed for good.
- **Riskiest assumption tested:** that a permitted opening-hours source exists at all.
  It did: the T-0017 refinement returned hours for 201 stations (T-0019), and the user
  chose to restore the UI now (D-019), starting this milestone early on 2026-11-26.
- **Exit criteria:** the decision is recorded (D-019 reverses D-006); the hours filters,
  badge and per-station hours work on the shipped data; the app carries no dead hours UI.

**Tickets**

- [x] T-0020: Restore the opening-hours UI on real data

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
- Pulled ahead of M4 at the user's request (2026-11-26); M4 stays open.
- **Exit criteria:** the site is reachable at `https://patsh90.github.io/stacja-demontazu/`;
  the list renders and the map loads on demand with no 404s under the subpath; with the map
  never opened there is no request to `leaflet.js` or a tile server; README records the
  URL; the local checklist passes at 360/390/768/1280 px in light and dark.

**Tickets**

- [x] T-0021: Prepare the site for GitHub Pages and publish it

## Parking lot

- T-0010: Normalize BDO localities that carry a house number (bug, milestone none) (2026-10-14)
- CEIDG/REGON enrichment once a token/key is available (D-012) (2026-10-14)
- Ask Panorama Firm (WeNet) for a data licence (2026-10-14)
- Geocode the ~170 skipped addresses and improve geocoding accuracy (2026-10-14)
- GUGiK geocoding as a Nominatim fallback for Polish addresses (2026-10-14)
- PRG point-in-polygon voivodeship assignment (2026-10-14)
- Service worker for an offline app shell (2026-10-14)
- Commit `data/source/bdo-all.json` for a reproducible offline build (2026-10-14)

## Dropped

- Google Maps / Google Places scraping: forbidden by their terms and by the project's
  non-goals (2026-10-14)
