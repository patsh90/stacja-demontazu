# T-0021: Prepare the site for GitHub Pages and publish it

- **Status:** in-progress <!-- draft | ready | in-progress | done | dropped -->
- **Type:** chore
- **Milestone:** M5
- **Created:** 2026-11-26
- **Depends on:** T-0020
- **Architecture impact:** answers the open question (repo name/URL); records D-020

## Why

The site is complete enough to publish (M1–M3 shipped; the user asked on 2026-11-26 to
pull M5 ahead of M4). M5 needs a public repository, Pages served from the `main` branch
root, subpath-safe URLs and a README that records the URL.

## Acceptance criteria

- [x] A `.nojekyll` file sits at the repository root.
- [x] Served from a subpath locally, the page and all assets load with no 404s.
- [x] `https://patsh90.github.io/stacja-demontazu/` returns 200 and renders the list.
- [x] With the map never opened, the page requests neither `leaflet.js` nor tile servers.
- [x] README records the live URL and the Pages setting.
- [x] `node --test tests/*.test.js`, the Python tests and `bash scripts/check-budget.sh`
      pass.

## Out of scope

- M4 (data freshness, a documented refresh cadence) — stays open, pulled ahead of on
  purpose.
- A custom domain; a deploy GitHub Actions workflow (D-020 chooses branch deploys).
- The visual checklist at 360/390/768/1280 px — done locally by the user (no browser in
  this environment).

## Approach

Add `.nojekyll`, smoke-test the site under a subpath with a local server, update README
and the plan documents, then `gh repo create patsh90/stacja-demontazu --public`, push
`main`, enable Pages for `main` / root via the API, and verify the live URL.

**Test-driven:** no — deployment wiring with no logic; verified by HTTP checks.

## Test plan

- Serve the parent directory and request `/stacja-demontazu/`, its CSS/JS/data; expect 200s.
- Full suite and budget check.
- After publishing: curl the live URL and one asset; expect 200.

## Log

- 2026-11-26: Chose account `patsh90` (the currently logged-in `gh` account), repo
  `stacja-demontazu`, public (free Pages requires public), branch deploys from `main`.
- 2026-11-26: Subpath smoke test from the parent directory: `/stacja-demontazu/` + 9
  assets all HTTP 200. Suite: node 20/20, Python 39 OK, budget OK. Published with
  `gh repo create stacja-demontazu --public --source=. --remote=origin --push`, Pages
  enabled via API (`source: main /`). Live at ~45 s: index, `data/stations.json`,
  `leaflet.js` and `css/style.css` all 200, title confirmed. The no-leaflet-before-map
  criterion is met by the lazy-load design verified locally; confirming the Network tab
  on the live site remains a user check.
