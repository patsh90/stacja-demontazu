# Code conventions: HTML, CSS, JavaScript

Goal: code that a reader understands at first glance, that browsers handle natively, and that
stays small. When two ways work, pick the one that uses a built-in browser feature.

## HTML

Use the element that means what you want. Browsers then give you keyboard support,
accessibility, and behaviour for free.

| You want… | Use | Not |
|---|---|---|
| something that does an action on this page | `<button type="button">` | `<div onclick>`, `<a href="#">` |
| something that goes to another page or URL (phone, navigation) | `<a href="…">` | `<button>` with JS navigation |
| a group that opens and closes | `<details>` + `<summary>` | a div toggled with JS |
| a form field | `<label>` + `<input>`/`<select>` | a placeholder instead of a label |
| submitting a text field with Enter | `<form>` with a `submit` handler | a `keydown` listener for Enter |
| a list of stations | `<ol>`/`<ul>` + `<li>` | a stack of `<div>`s |
| repeated markup built in JS | a `<template>` in index.html, cloned in JS | long HTML strings in JS |
| a live message (result count, errors) | `<p role="status">` | `alert()` |

Rules:
- Every input has a visible `<label>` or, only when the design has no room, a `.visually-hidden` label.
  A placeholder is a hint, not a label.
- Buttons always have `type="button"` unless they submit a form.
- Headings go in order: `h1` (page), `h2` (voivodeship group or "Najbliższe stacje"), `h3` (station).
- Toggle buttons use `aria-pressed="true|false"`. Disclosure buttons use `aria-expanded` and `aria-controls`.
- Hide things with the `hidden` attribute (`el.hidden = true`), not with inline styles or extra classes.
- Links that open a new tab have `target="_blank" rel="noopener"`.
- Phone numbers are links: `<a href="tel:+48600100200">600 100 200</a>`.
- Use helpful input attributes on phones: `type="search"`, `enterkeyhint="search"`,
  `autocomplete="off"` for the station search, `autocomplete="address-level2"` for the city field.
- Scripts: one `<script type="module" src="js/main.js">` in `<head>`. Modules are deferred
  automatically, so no `defer` and no scripts at the end of `<body>`.

## CSS

Structure of `style.css` (keep this order): tokens, base, app shell, header, results, map,
hover, desktop.

Rules:
- **Mobile-first.** Base rules are for phones. Add desktop changes only inside
  `@media (min-width: 900px)`. Do not write `max-width` media queries.
- **Tokens.** Colours, spacing, radius, and the touch size live as custom properties in `:root`.
  Use `var(--accent)` and never a raw hex value in a component rule. Dark mode only redefines
  tokens inside `@media (prefers-color-scheme: dark)`, so components need no dark rules of their own.
- **Class selectors only**, one level where possible: `.station__name`, not `.results li h3`.
  No id selectors for styling (ids are for JS and labels). Naming: `block`, `block__element`,
  `block--variant` (e.g. `.badge--open`).
- **State in attributes**, styled with attribute selectors: `[aria-pressed="true"]`,
  `[aria-expanded="true"]`, `.app[data-view="map"]`, `details[open]`. Do not add `.is-active`
  classes in JS when an ARIA attribute already says the same thing.
- **Layout** with flexbox (one row or column) and grid (two dimensions). Use `gap` for spacing
  between siblings, not margins on children.
- Grid columns that hold form fields use `minmax(0, 1fr)`. Flex children that hold inputs get
  `min-width: 0`. This prevents sideways scrolling on narrow phones.
- **Units:** `rem` for font sizes and spacing, `px` only for borders and the touch-target token.
  Inputs and selects are `font-size: 1rem` minimum (iOS zooms in on smaller text).
- **No `!important`**, except the existing `[hidden]` rule. If a rule does not apply, fix the
  selector.
- Hover styles go inside `@media (hover: hover)` so they do not stick after a tap on phones.
- Never remove focus outlines. Use `:focus-visible` for the outline.
- Colour is never the only signal: "Otwarte teraz" / "Zamknięte" is written as text, and today's
  hours are both bold and labelled "(dziś)".
- No web fonts (they cost 20–100 KB); the system font stack is intentional.
- No animations or transitions beyond what already exists. If you add one, wrap it in
  `@media (prefers-reduced-motion: no-preference)`.

## JavaScript

Rules:
- ES modules, `import`/`export`, strict mode by default. No global variables; everything lives
  in module scope.
- `const` by default, `let` when the value changes, never `var`. Always `===` and `!==`.
- **Pure functions in `utils.js`**: they take values and return values. No `document`, no
  `window`, no `fetch` in that file. Test each one.
- **Small functions with clear names** (`renderGroups`, `setCenter`, `formatPhone`). If a function
  needs a comment to explain what it does, rename or split it. Comments explain *why*.
- **Find elements once**, at the top of main.js, in the `els` object. Use `getElementById` for
  unique elements and `querySelector` for classes inside a cloned template.
- **Event delegation**: one listener on the list container, then
  `event.target.closest('[data-action="…"]')`. Do not add a listener to every station.
  Use `data-*` attributes to pass ids from markup to JS (`button.dataset.id`).
- **Build DOM safely**: clone the `<template>`, fill it with `textContent` and attributes.
  Batch inserts with a `DocumentFragment` or `replaceChildren()`.
- **Async**: use `async`/`await` with `try`/`catch`. Check `response.ok` after `fetch`.
  Every failure shows a Polish message in the status line and logs the error to the console.
- **Numbers from forms**: `Number(select.value)`. Values from `dataset` and the URL are strings;
  convert on purpose.
- **Dates and times**: never `getDay()`/`getHours()` for opening hours. Use `warsawNow()`.
- **Sorting text**: use the shared `Intl.Collator('pl')` (via `sortByName`), never `a < b` or
  plain `.sort()`, which puts "Ł" and "Ś" in the wrong place.
- **Plurals**: `pluralPl(count, STATION_FORMS)`.
- **Number formatting**: Polish decimal comma via `toLocaleString('pl-PL', …)` (see `formatDistance`).
- Debounce text input (150 ms). Selects and checkboxes re-render immediately.
- No `console.log` left in committed code; `console.error` inside a `catch` is fine.
- Keep formatting consistent with existing files: 2-space indent, single quotes, semicolons,
  trailing commas in multi-line lists.

## Example: adding a new filter (the whole path)

Task: "only stations that have a phone number".

1. **utils.js**: add `hasPhone` to the filters object handled by `filterStations`:
   ```js
   if (filters.hasPhone && !station.phone) continue;
   ```
   Add a test with one station with a phone and one without.
2. **index.html**: add a checkbox to `#filters-panel`, following the existing
   "Otwarte teraz" markup:
   ```html
   <label class="check">
     <input id="filter-phone" type="checkbox"> Tylko z telefonem
   </label>
   ```
3. **main.js**:
   - `state.hasPhone = false`
   - add `els.hasPhone`
   - a `change` listener that sets state and calls `render()`
   - pass `hasPhone: state.hasPhone` in `render()`
   - add it to `syncControls()`, `readUrl()`, `writeUrl()`, `updateFiltersCount()` and
     `hasActiveSearch()`
4. Run the tests and the budget check, then check it at 360 px and 1280 px.

If you skip one of those places in step 3, the filter will half-work (for example it will not
survive a page reload, or the filter badge count will be wrong). Search main.js for `openNow`
to see every place a filter must appear.
