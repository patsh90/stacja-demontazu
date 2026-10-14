# T-0007: Match BDO records to the right Panorama Firm listing

- **Status:** done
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

- [x] On a labelled sample of hard records — a rural "village + number", a multi-firm
      premises, a very long legal name, and a diacritic-heavy name — every record that has a
      real listing resolves to the correct one and returns its phone/website; every record
      that has none returns null.
- [x] Matching uses the name plus, where available, city, street, house number, postcode and
      voivodeship, and accepts only a single unambiguous best listing; ties and weak matches
      stay null (D-014).
- [x] Each lookup records why it matched or did not (score/reason) for the review file (T-0005).
- [x] No record in the sample gets another firm's phone or website.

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

2026-10-14: Improved matching. `_pf_queries` now extracts a quoted brand (straight or curly
quotes), drops more legal/dynamic boilerplate, and offers de-hyphenated and shorter forms;
`_pf_city` trims stray house numbers from BDO localities; `_pf_stem` treats two Panorama Firm
cards of the same firm as one, so such a tie is no longer discarded; `_pf_address_ok` rejects a
listing whose postcode contradicts the record. Each candidate query is now fetched and verified,
and a mismatch falls through to the next query instead of ending the search. A read `TimeoutError`
was also caught (it had crashed a run). 22 Python tests (12 new) cover the helpers and both
lookup paths.

Measured on the 8-record labelled sample (rural, shared premises, long names, diacritics):
contacts went from **3/8 to 6/8**. The two remaining nulls are genuinely absent from Panorama
Firm ("AUTOKOMPLEKS" in Gumna; "ANIBAS" in Gubin — the only ANIBAS is a different person in
opolskie). 000586930 resolves to the correct card (Gnieźnieńska 51C, postcode verified) but it
carries no phone; a second card of the same firm sometimes surfaces with a contact, so coverage
there fluctuates with search results.

Follow-up raised: T-0010 (BDO localities like "Przesiadłów /99" reach `stations.json`).
