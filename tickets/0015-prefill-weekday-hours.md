# T-0015: Prefill weekday hours in the manual tool

- **Status:** done
- **Type:** feature
- **Milestone:** M2
- **Depends on:** T-0014
- **Architecture impact:** none

## Why

Most stations share one weekday pattern. Typing it into seven inputs each time is the main
friction in hand-entering hours, so one value plus one click should fill Monday–Friday.

## Acceptance criteria

- [x] The hours block has a value field and a "Uzupełnij pn–pt" button; clicking it (or pressing
      Enter in the field) copies the value into Monday–Friday and marks the row touched.
- [x] Saturday and Sunday are left untouched, to be set separately.
- [x] "Wyczyść godziny" and "Zapisz" still work; hours are still normalised on save.
- [x] The embedded page JavaScript passes `node --check`.

## Out of scope

- Other prefill patterns (e.g. Mon–Sat) and any server change.

## Approach

Client-only: a small row above the seven inputs in `manual_ui.py`'s embedded page.

**Test-driven:** no — DOM behaviour judged by eye; verified with a local run and `node --check`.

## Test plan

- Run the tool, type `8-16`, click "Uzupełnij pn–pt"; confirm Pn–Pt fill and So/Nd stay empty;
  save and confirm the stored hours are normalised.

## Log

2026-10-15: Added the prefill row; `node --check` on the extracted script passes.
