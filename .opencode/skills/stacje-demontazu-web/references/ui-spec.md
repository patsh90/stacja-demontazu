# UI spec: phones and desktops

## Who uses this and for what

Most visitors arrive on a phone, often from a search engine, with one job: *find a legal place
to scrap a car near me, and call or drive there*. Some browse on a desktop by voivodeship.
Design every change around three actions: **find** (search, location), **judge** (distance,
open now, hours), **act** (call, navigate).

Priorities, in order: fast on a weak phone connection > readable > easy to tap > pretty.

## Visual direction

A public-service directory with a recycling-green accent. Quiet, clear, and trustworthy, not
a marketing page.

- One accent colour (`--accent`, green) for primary actions, the active view button, and the
  "open" state. Everything else is neutral.
- System font stack, no web fonts. Sizes: 1rem body, 1.0625rem station names, 0.875rem
  secondary text, 1.25rem page title on desktop.
- Stations are separated by thin lines, not shadowed cards.
- No hero image, no illustrations, no decorative icons. Text labels on buttons.
- Colours come only from the tokens in `style.css`. Dark mode is handled by the tokens.
- Map tiles stay light in dark mode; that is accepted.

## Layout

One breakpoint: **900 px**. Below it is the phone layout, at or above it the desktop layout.
Tablets in portrait (768 px) use the phone layout; that is intended.

### Phone (< 900 px)

The page never scrolls as a whole. The header stays at the top, and only the list scrolls.

```
┌──────────────────────────────┐
│ Stacje demontażu pojazdów    │  h1, small
│ [Nazwa, miasto, telefon ][Blisko mnie]│  search + primary action
│ [Filtry ①]        [Lista|Mapa]│  filters toggle + view switch
│ ┌ filters panel (hidden) ──┐ │
│ │ Województwo  │ Otwarte w │ │  2 columns
│ │ □ Otwarte teraz│ Promień │ │
│ │ Miejscowość [    ][Ustaw]│ │  full width
│ └──────────────────────────┘ │
│ Twoja lokalizacja  Wyczyść   │  only when a location is set
│ 42 stacje                    │  status line (role=status)
├──────────────────────────────┤
│ › Dolnośląskie            12 │  sticky group header
│ › Kujawsko-pomorskie       7 │
│ ⌄ Lubelskie                3 │
│   Station name               │
│   2,4 km  [Otwarte teraz]    │
│   ul. …, 20-001 Lublin       │
│   [600 100 200][Nawiguj][Na mapie]│
│   ▸ Dziś: 8:00–16:00         │
│ …                            │
│ footer: data date, sources   │
└──────────────────────────────┘
```

"Mapa" view: the same header, and the map fills the rest of the screen instead of the list.
"Na mapie" on a station switches to the map view and opens that station's popup.

### Desktop (≥ 900 px)

```
┌──────────────────┬─────────────────────────────┐
│ header (same)    │                             │
│ filters open by  │            map              │
│ default          │   (always visible, loads    │
│ status           │    at startup on desktop)   │
├──────────────────┤                             │
│ list (scrolls)   │                             │
│                  │                             │
└──────────────────┴─────────────────────────────┘
  360–440 px            rest of the width
```

The "Lista/Mapa" switch is hidden on desktop. "Na mapie" pans the map without leaving the list.

## Components

**Search field**: one field for name, city, street, postcode, and phone. It searches while
typing (debounced). Enter closes the phone keyboard. The placeholder must fit at 360 px width
without cutting a word in the middle.

**"Blisko mnie" button**: the primary (green) button. It asks for geolocation. While waiting,
the button is disabled and the status shows "Ustalanie lokalizacji…". If permission is denied,
show the fallback message (see Copy) and keep everything else working.

**Filters panel**: a disclosure button with `aria-expanded`. It is closed by default on phones
and open by default on desktop. The count badge on the button shows the number of active
filters (voivodeship, open now, day). "Promień" is disabled until a location is set.

**Location bar**: shows where distances are measured from ("Twoja lokalizacja",
"Punkt na mapie", the typed city name, or "Punkt z linku") and a "Wyczyść" link-style button.

**Voivodeship group**: `<details>`, collapsed by default. The summary shows the name
(capitalized, e.g. "Dolnośląskie") and the count. It is sticky while scrolling its stations.
Groups open automatically when only one group has results, or when a search or filter leaves
60 results or fewer. Groups with no results are not shown.

**Station item**: in this order:
1. name (`h3`)
2. meta row: distance (only with a location) and the open/closed badge (only when hours are known)
3. address
4. actions: phone (only when known; the number is the button text), "Nawiguj", "Na mapie"
5. hours: `<details>` whose summary shows today ("Dziś: 8:00–16:00" or "Dziś: nieczynne"),
   expanding to the full week with today in bold and marked "(dziś)". If hours are unknown,
   show "Godziny otwarcia: brak danych" instead.

**Map**: circle markers in the accent colour with a white outline. The user's point and radius
circle are drawn in the focus blue. Popup: name, address, "Nawiguj". Clicking the map sets the
location. The map is limited to the area around Poland.

## States (each must look intentional)

| State | What the user sees |
|---|---|
| loading data | status "Wczytywanie danych…", empty list |
| data failed | status "Nie udało się wczytać listy stacji. Sprawdź połączenie i odśwież stronę." |
| no results, no location | "Brak stacji dla tych kryteriów. Zmień wyszukiwanie albo filtry." |
| no results in radius | "Brak stacji w tym promieniu. Zwiększ promień albo zmień filtry." |
| hour filter skipped stations | status adds ". Pominięto 8 stacji bez godzin otwarcia" |
| geolocation denied or unavailable | status explains and points to typing a city or clicking the map |
| place not found | "Nie znaleziono miejscowości „X”." |
| map failed to load | "Nie udało się wczytać mapy. Lista działa normalnie." (the list keeps working) |

## Copy (Polish)

Write in plain, short Polish. Sentence case (only the first letter is capitalized). Button text says
exactly what happens. No exclamation marks, no apologies ("Przepraszamy"), no marketing tone.

| Element | Text |
|---|---|
| page title (h1) | Stacje demontażu pojazdów |
| search placeholder | Nazwa, miasto, telefon |
| location button | Blisko mnie |
| filters button | Filtry |
| view switch | Lista / Mapa |
| voivodeship select default | Wszystkie |
| day select default | Dowolny dzień |
| open-now checkbox | Otwarte teraz |
| radius label | Promień |
| place field label / button | Miejscowość lub kod pocztowy / Ustaw |
| clear location | Wyczyść |
| nearest list heading | Najbliższe stacje |
| badges | Otwarte teraz / Zamknięte |
| station actions | {phone number} / Nawiguj / Na mapie |
| missing hours | Godziny otwarcia: brak danych |
| result count | 1 stacja · 3 stacje · 5 stacji (always via `pluralPl`) |
| footer | Dane: stan na {DD.MM.RRRR}. Źródła: … Przed wizytą zadzwoń i potwierdź godziny. |

Numbers use the Polish decimal comma ("2,4 km"). Times use 24-hour format with a colon ("8:00–16:00",
en dash between times).

## Touch and accessibility

- Every tappable element is at least 44 × 44 px (`--tap`). Leave at least 8 px between neighbours.
- Contrast is at least 4.5:1 for text in both light and dark mode. Check new token values.
- Everything works with the keyboard alone: Tab order follows the visual order, `<details>`
  opens with Enter/Space, and the focus outline is visible.
- The status line is `role="status"` so screen readers hear result counts; do not add a second
  live region.
- The page must stay usable at 200% browser zoom and with the system font size increased.
- Respect `prefers-reduced-motion` (map animations are already switched off in map.js).

## Manual checklist

Run this at 360, 390, 768, and 1280 px wide (dev tools device toolbar), in light and dark mode.

1. No sideways scrolling at any width, with filters open and closed.
2. The search placeholder is readable at 360 px.
3. Typing "lodz" finds stations in Łódź; "600 100" finds by phone; a postcode finds by postcode.
4. Filters: every select and the checkbox change the list at once; the badge count is correct.
5. "Blisko mnie": allow → flat list sorted by distance with "x,x km"; deny → clear message.
6. Changing "Promień" updates the list and the circle on the map.
7. Phone: "Mapa" shows a map that fills the space below the header with no grey area; "Lista"
   shows the list again; "Na mapie" opens the right popup.
8. Desktop: map and list side by side; "Na mapie" pans the map; the list scrolls independently.
9. Voivodeship groups: collapsed on first load; the header sticks while scrolling a long group;
   the open state is kept while browsing without a search.
10. Station item: phone link starts a call on a phone; "Nawiguj" opens directions in a new tab;
    today's hours are bold and labelled "(dziś)".
11. Reload the page with a search and filters active: the same state comes back from the URL.
12. With the phone layout and the map never opened, Network shows no `leaflet.js` and no tiles.
13. Keyboard only: you can reach and use search, filters, groups, and station actions.
