# T-0007: Match BDO records to the right Panorama Firm listing

- **Status:** draft
- **Type:** feature
- **Milestone:** M2
- **Created:** 2026-10-14
- **Depends on:** T-0005
- **Architecture impact:** none (internal); records D-014

## Why

The current match strips legal boilerplate from the name and scores the address path, but
it is brittle. Sharing an address with other firms, long registered names, and rural
"village + number" addresses can produce a wrong listing — someone else's phone — or none.
A wrong phone is worse than a missing one, so the match must be made reliable and its
uncertainty visible.

## Acceptance criteria

- [ ] On a labelled sample of hard records — a rural "village + number", a multi-firm
      premises, a very long legal name, and a diacritic-heavy name — every record that has a
      real listing resolves to the correct one and returns its phone/website; every record
      that has none returns null.
- [ ] Matching uses the name plus, where available, city, street, house number, postcode and
      voivodeship, and accepts only a single unambiguous best listing; ties and weak matches
      stay null (D-014).
- [ ] Each lookup records why it matched or did not (score/reason) for the review file (T-0005).
- [ ] No record in the sample gets another firm's phone or website.

## Out of scope

- The diagnostics plumbing (T-0005).
- The full register run (T-0008).

## Approach

Work from the diagnostics saved by T-0005: inspect real search pages and listing paths,
then tighten name cleaning (`_pf_queries`) and path scoring (`_pf_score`) — normalise
diacritics, compare the house number, require a city match, reject ties. Stay conservative.
Introduce a small standard-library Python test file (`tests/test_enrich.py`, `unittest`) for
the pure helper — or extend the one added in T-0006 — and add its command to `ARCHITECTURE.md`.

**Test-driven:** yes — the name cleaning and path scoring are pure and stated as inputs and
outputs; write the labelled sample cases first.

## Test plan

- Unit tests for name cleaning (legal boilerplate, quotes, initials) and path scoring
  (city/street/number present or not, ambiguity), using the labelled sample.
- A `--limit` run over the labelled sample, checking each phone against the known listing.

## Log
