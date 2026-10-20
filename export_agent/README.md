# Stations export — for contact refinement

This folder hands the remaining contact work to another agent. It contains the station list,
its provenance, the formats, the sources that may be used, and the exact shape to return
results in.

## What the data is

The **662 authorized vehicle dismantling stations** (*stacje demontażu pojazdów*) that the site
ships, taken from the official **BDO register** (Polish Ministry of Environment). Addresses were
geocoded through **OpenStreetMap / Nominatim**. Phone, website and opening hours are only
partially filled.

## Files

| File | Contents |
| --- | --- |
| `stations.csv` | One row per station: address, coordinates, current contact fields, opening hours, and what is missing. |
| `README.md` | This file. |

## Where it comes from (pipeline in this repo)

```
scripts/fetch_bdo.py        BDO register  -> data/source/bdo-all.json
scripts/enrich_contacts.py  contacts       -> data/contact_cache.json   (Panorama Firm, OSM)
scripts/manual_ui.py        hand entry     -> data/manual_contacts.json
scripts/build_data.py       geocode+merge  -> data/stations.json  (the site's data; the CSV is built from this)
scripts/export_agent.py     this CSV
```

Run anything with `uv`: `uv run --no-project python3 scripts/build_data.py --no-geocode`.

## Columns

| Column | Meaning |
| --- | --- |
| `id` | BDO registration number; the stable key. |
| `nip` | Tax id — useful for the official registers (CEIDG, REGON). |
| `name` | Name as registered in BDO (often a long legal name). |
| `street`, `postcode`, `city`, `voivodeship` | Address. Any field may be empty. |
| `lat`, `lng` | Coordinates from OpenStreetMap/Nominatim (5 decimals). |
| `phone`, `website` | Current values, or empty. |
| `hours_known` | `yes`/`no`. `no` = opening hours unknown (not "closed"). |
| `hours_mon` … `hours_sun` | Only when `hours_known=yes`: `8:00-16:00`, `8:00-12:00, 13:00-16:00` (midday break), `0:00-24:00`, or `nieczynne` (closed). |
| `src` | Where the contact came from: `bdo`, `manual`, `osm`, `panoramafirm`. |
| `has_phone`, `has_website`, `has_hours` | `yes`/`no` shortcuts. |
| `missing` | Comma list of what is missing: `phone`, `website`, `hours`. Empty = complete. |

## What is missing (current)

| Missing | Rows |
| --- | --- |
| phone, website, hours | 334 |
| website, hours | 208 |
| hours only | 115 |
| phone, hours | 4 |
| (nothing) | 1 |

Totals: phone 324, website 120, hours 1 out of 662.

## Sources that may be used — and ones that may not

**Allowed:**
- Official registers: **CEIDG** (`dane.biznes.gov.pl`), **GUS REGON** (BIR1.1) — both need a
  free token/key.
- **OpenStreetMap** (Overpass / Nominatim), ODbL, with attribution.
- **The firm's own website** — fair game to read for its phone, email and hours.

**Not allowed** (terms forbid reuse; do not scrape):
- **Google Maps / Places** — caching/redistribution of place content is restricted.
- **Panorama Firm**, Firmy.net, Aleo and similar directories — their regulamin forbids copying
  or reusing their data.
- Any invented value. Unknown stays empty; a wrong phone is worse than none.

## Return format

Either a CSV with `id,phone,website,hours_mon,hours_tue,hours_wed,hours_thu,hours_fri,hours_sat,hours_sun`
(the last seven in the `hours_*` format above), or the manual cache shape:

```json
{
  "000153973": {
    "phone": "797638890",
    "website": "https://example.pl",
    "hours": ["0800-1600","0800-1600","0800-1600","0800-1600","0800-1600","0800-1300",""]
  }
}
```

Rules: `phone` digits with optional `+48`; `website` a full `http(s)://` URL; an empty hours day
means **closed**; omit `hours` entirely when unknown (do not send seven closed days). Rebuild
with `build_data.py --manual <file>` to fold the results into `stations.json`.

## Notes

- **171** further BDO records are *not* in this CSV: they could not be geocoded (or had no
  locality) and so cannot be placed on the map. Fixing those is a separate job.
- About **75** coordinates are only locality-level (village/hamlet), so a pin may be a few
  hundred metres off; the register works for street-level hits.
- The site currently has **no opening-hours display** (removed until the data exists); entered
  hours are stored and ready.