# Data contract: data/stations.json

The file is produced by a separate Python pipeline (geocoding, voivodeship assignment,
validation). The frontend only reads it. Do not change the format from the frontend side; if a
change is needed, it must be made in both the pipeline and `toStation()` in utils.js, and `v`
must be increased.

## Shape

```json
{
  "v": 2,
  "updated": "2026-09-18",
  "woj": ["dolnośląskie", "kujawsko-pomorskie", "lubelskie", "lubuskie", "łódzkie",
          "małopolskie", "mazowieckie", "opolskie", "podkarpackie", "podlaskie", "pomorskie",
          "śląskie", "świętokrzyskie", "warmińsko-mazurskie", "wielkopolskie",
          "zachodniopomorskie"],
  "s": [
    ["id", 51.10790, 17.03850, 0, "Name", "ul. Długa 1", "50-001", "Wrocław",
     "+48600100200", ["0800-1600","0800-1600","0800-1600","0800-1600","0800-1600","0800-1300",""], "bdo",
     "https://example.com"]
  ]
}
```

Rows are arrays (not objects) because it keeps the file smaller. `toStation()`
converts each row to an object once at load time; the rest of the code only uses the objects.

| Index | Field | Type | Notes |
|---|---|---|---|
| 0 | id | string | stable across data updates |
| 1 | lat | number | 5 decimals |
| 2 | lng | number | 5 decimals |
| 3 | woj | integer | index into `woj` (0–15) |
| 4 | name | string | as registered |
| 5 | street | string or null | street + number, or "village + number" |
| 6 | postcode | string or null | "NN-NNN" |
| 7 | city | string or null | |
| 8 | phone | string or null | digits, may start with "+48" |
| 9 | hours | array of 7 strings, or null | see below |
| 10 | src | string | data source code: "bdo", "ceidg", "osm", "panoramafirm", "www", "manual" |
| 11 | website | string or null | `v: 2` only; http(s) URL. Absent in `v: 1` rows |

`null` always means *unknown*. The UI shows "brak danych" for unknown values and must never
guess them.

## Station object (after `toStation()`)

```js
{
  id, lat, lng, woj, name, street, postcode, city, phone, hours, src, website,
  address,      // "ul. Długa 1, 50-001 Wrocław" (formatAddress)
  searchText,   // normalize(name + street + postcode + city): lowercase, no diacritics
  phoneDigits,  // "48600100200"
}
```

## Opening hours

`hours` is `null` (unknown) or exactly 7 strings, **Monday first**, Sunday last.

| Day value | Meaning |
|---|---|
| `""` | closed that day |
| `"0800-1600"` | open 8:00–16:00 |
| `"0800-1200,1300-1600"` | open in two ranges (lunch break) |
| `"2200-0200"` | open past midnight (the end is on the next day) |
| `"0000-2400"` | open all day |

The end time is exclusive: a station with "0800-1600" is closed at 16:00 exactly.

Day indexes everywhere in the app: 0 = Monday … 6 = Sunday. JavaScript's `Date.getDay()` uses
0 = Sunday, which is why the app uses `warsawNow()` instead.

Functions (all in utils.js, all tested):
- `warsawNow(date?)` → `{ day, minutes }` in Polish time
- `isOpenAt(hours, day, minutes)` → `true` / `false` / `null` (unknown)
- `isOpenOnDay(hours, day)` → `true` / `false` / `null`
- `formatDay(text)` → "8:00–12:00, 13:00–16:00" or "nieczynne"

## Filtering

`filterStations(stations, filters, now)` applies filters in this order:
voivodeship → search text/phone → radius → hours.
It returns `{ items: [{ station, distance }], missingHours }`.

- `distance` is `null` when no location is set.
- `missingHours` counts stations that matched everything else but were dropped because an hour
  filter is active and their hours are unknown. The status line reports it, so users know the
  list is incomplete, not empty.
- Search: the query is normalized and split into words; every word must appear in
  `searchText`. Also, if the query has 3 or more digits, a phone number containing those digits
  matches.

## Size

The budget for `stations.json` is 80 KB gzipped. At about 1,000–1,500 stations with full
hours it should fit. If it does not, report it to the user; do not split the file on your own.

## Voivodeship order

The `woj` array is in Polish alphabetical order and the list shows groups in that order.
Display names are capitalized with `capitalize()` ("dolnośląskie" → "Dolnośląskie").
In URLs the voivodeship is stored by name (`?woj=dolnośląskie`), not by index, so links stay
readable.
