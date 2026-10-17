# T-0016: Open a Google search from the firm name

- **Status:** done
- **Type:** feature
- **Milestone:** M2
- **Depends on:** T-0013
- **Architecture impact:** none

## Why

Finding a station's phone or website by hand means searching the firm. Clicking its name
should do that, instead of copying the name into a search box.

## Acceptance criteria

- [x] The firm name is a link that opens a Google search for the name and city in a new tab
      (`target="_blank" rel="noopener"`).
- [x] The rest of the row (badges, address, fields) is unaffected; the embedded script still
      passes `node --check`.

## Out of scope

- Other search engines, and a map link on the address.

## Approach

Client-only: the name becomes an `<a>` in `manual_ui.py`'s embedded page.

**Test-driven:** no — DOM behaviour judged by eye; verified with `node --check` and a local run.

## Test plan

- Run the tool, click a firm name, confirm a new tab searches `"<name> <city>"`.

## Log

2026-10-15: Added the link; `node --check` on the extracted script passes.
