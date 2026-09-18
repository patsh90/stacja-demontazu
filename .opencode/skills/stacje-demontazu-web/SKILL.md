---
name: stacje-demontazu-web
description: Build and change the static GitHub Pages site that lists authorized vehicle dismantling stations (stacje demontażu pojazdów) in Poland, with search, filters, a list grouped by voivodeship, nearest stations by radius, and a lazy-loaded Leaflet map. Use this skill for ANY task in this repository that touches index.html, CSS, JavaScript, layout, phone or desktop behaviour, the map, the list, search, filters, opening hours, or loading stations.json, even a small fix. It defines the file layout, the plain HTML/CSS/JS conventions (no frameworks), the UI spec for phones and desktops, the data contract, and the checks that must pass before a task is done.
license: MIT
compatibility: opencode
---

# Stacje demontażu: frontend skill

You are working on a small static website. It must stay small, fast, and simple.
Plain HTML, CSS, and JavaScript only. No frameworks, no bundler, no npm runtime dependencies.
The UI text is Polish. Code, comments, and commit messages are English.

## 1. Read before you code

Paths below are relative to this skill's directory.

| If the task involves… | Read first |
|---|---|
| any HTML, CSS, or JS change | `references/code-conventions.md` |
| layout, look, phones/desktop, buttons, copy text, accessibility | `references/ui-spec.md` |
| stations.json, filtering, search, opening hours, distances | `references/data-contract.md` |

Read the whole reference file, not just the start. They are short.

## 2. Starting a new project

If the repository has no `index.html` yet, copy the starter. It already works end to end:
search, filters, grouped list, nearest stations, lazy map, URL state, dark mode.

```bash
cp -r <skill-dir>/assets/starter/. .
cp <skill-dir>/scripts/check-budget.sh scripts/check-budget.sh   # create scripts/ first
cp data/stations.sample.json data/stations.json                 # development only
mkdir -p vendor/leaflet
curl -L -o vendor/leaflet/leaflet.js  https://unpkg.com/leaflet@1.9.4/dist/leaflet.js
curl -L -o vendor/leaflet/leaflet.css https://unpkg.com/leaflet@1.9.4/dist/leaflet.css
```

Leaflet is self-hosted on purpose: never load it from a CDN URL in the page.
If the repository already has these files, work with them; do not re-copy the starter over them.

## 3. File map (one job per file)

```
index.html            structure only: header, filters, results, map pane, <template> for a station
css/style.css         all styles; tokens at the top; mobile-first; one desktop breakpoint (900px)
js/utils.js           PURE functions (no DOM, no fetch): search, filters, hours, distance, formatting
js/render.js          builds the DOM for one station from the <template>
js/map.js             lazy Leaflet loading, markers, radius circle, popups
js/main.js            state, events, render(), URL state, geolocation, place search
tests/utils.test.js   tests for utils.js (node --test)
data/stations.json    the data (built by a separate Python pipeline; never hand-edit in bulk)
vendor/leaflet/       leaflet.js + leaflet.css (1.9.4)
scripts/check-budget.sh   size budget check
```

Where does new code go?
- It computes something from data and does not touch the page → `utils.js` plus a test.
- It creates station markup → `render.js` (change the `<template>` in index.html if the structure changes).
- It is about the map → `map.js`.
- It reacts to user input or changes state → `main.js`.

## 4. How the app works (keep this shape)

```
user event ──► update `state` (main.js) ──► render() ──► list DOM + status + URL + map
```

- `state` in main.js is the single source of truth. Handlers change `state`, then call `render()`.
  Do not edit list DOM inside event handlers.
- `render()` calls the pure `filterStations()` from utils.js, then rebuilds the result list.
- Without a location, the list shows collapsible voivodeship groups (`<details>`), alphabetical.
  With a location, the list shows one flat "Najbliższe stacje" list sorted by distance.
- The map loads only when its container becomes visible (IntersectionObserver), or when the
  user taps "Mapa" or "Na mapie". Never load Leaflet at startup.

## 5. Workflow for every task

1. Read the matching reference file(s) from section 1.
2. Find the code you need to change (search for ids and class names). Make the smallest change
   that does the job. Edit the existing file; do not rewrite whole files.
3. If you add or change logic in `utils.js`, add or update a test in `tests/utils.test.js`.
4. Run the checks:
   ```bash
   node --test tests/*.test.js
   bash scripts/check-budget.sh
   ```
   Both must pass. If the budget fails, remove code before adding more; do not raise the limit
   without asking the user.
5. Serve and check in a browser: `python3 -m http.server 8000`, then open http://localhost:8000.
   ES modules do not work from `file://`, so always use a server.
6. Go through the manual checklist at the end of `references/ui-spec.md` at widths
   360, 390, 768, and 1280 px (browser dev tools, device toolbar).
7. Commit one logical change per commit, with a short English message.

## 6. Hard rules

- No frameworks, jQuery, bundlers, TypeScript, or CSS preprocessors. They add weight and build
  steps for no gain at this size.
- No `innerHTML`, `insertAdjacentHTML`, or `outerHTML` with station data. Use `textContent`,
  attributes, and the `<template>`. Station data comes from outside sources, so treat it as untrusted.
- No inline `style="…"` and no inline event attributes (`onclick="…"`).
- No third-party requests at startup. The only external requests allowed are map tiles (after the
  map is shown) and Nominatim (only when the user submits the place form).
- No `localStorage` for data. The URL holds shareable state.
- Keep all UI text in Polish, with correct diacritics (ą ć ę ł ń ó ś ź ż). Use `pluralPl()` for
  counts; never write "stacji(e)".
- Keep "open now" logic in Polish time via `warsawNow()`. Never use `new Date().getDay()`
  directly: it gives the visitor's local day, and Sunday is 0 there, not 6.
- Do not invent station data, opening hours, or phone numbers, not even as placeholders in
  `stations.json`. Missing values stay `null`.

## 7. Mistakes that break this app (check yourself)

- The map shows grey tiles after switching "Lista → Mapa": call `refreshMapSize()` after the
  container becomes visible or changes size (already in `loadMap()`; keep it there).
- The page scrolls sideways on a 360 px phone: a grid or flex child is too wide. Use
  `minmax(0, 1fr)` for grid columns and `min-width: 0` on flex children that hold inputs.
- iOS zooms in when an input is focused: input font size must be at least 16 px (`1rem`).
- Leaflet's CSS loads later and overrides your styles: use a more specific selector such as
  `.map.leaflet-container`, not `!important`.
- `hidden` elements still show: a component rule set `display`. The base rule
  `[hidden] { display: none !important; }` fixes it. Do not remove it.
- Search does not find "Łódź" when typing "lodz": search text must go through `normalize()`.
- A new filter works in the list but not on the map: the map must receive the same filtered
  `items` that the list uses (`updateMap(items, …)` in `render()`).
- The app works from the site root but not on GitHub Pages: use relative URLs
  (`data/stations.json`, not `/data/stations.json`). The site lives under `/<repo-name>/`.

## 8. Definition of done

- `node --test tests/*.test.js` passes and `bash scripts/check-budget.sh` passes.
- No errors in the browser console, except failed tile requests when you are offline.
- The manual checklist in `references/ui-spec.md` passes at 360, 390, 768, and 1280 px, in light
  and dark mode.
- With the map never opened, the Network tab shows no request to `leaflet.js` or the tile server
  (phone width).
- You report what you changed, which checks you ran, and anything you could not verify.
