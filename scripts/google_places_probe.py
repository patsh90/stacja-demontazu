#!/usr/bin/env python3
"""Dev-only: probe Google Places for a few hard records and write a report.

Needs a Places API (New) key in GOOGLE_API_KEY (or --api-key). It reads record ids
from data/pf_review.md (spread across failure reasons) or --ids, and writes
data/google_probe.md plus data/google_probe.json. It does NOT modify
data/contact_cache.json -- this is an experiment on a handful of records.

Terms: the Google Maps Platform terms restrict caching and redistribution of place
content. Treat this as a one-off experiment, not a data source to ship.

Usage:
  GOOGLE_API_KEY=... python3 scripts/google_places_probe.py [--count 10] [--ids a,b,c]
"""
import argparse
import json
import os
import random
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import normalize, parse_address_html, split_street_city  # noqa: E402

SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ("places.id,places.displayName,places.formattedAddress,"
              "places.nationalPhoneNumber,places.websiteUri,places.primaryType")


def places_search(query, key, retries=3):
    body = json.dumps({"textQuery": query, "languageCode": "pl",
                       "regionCode": "PL", "pageSize": 5}).encode("utf-8")
    headers = {"Content-Type": "application/json", "X-Goog-Api-Key": key,
               "X-Goog-FieldMask": FIELD_MASK}
    for attempt in range(1, retries + 1):
        try:
            request = Request(SEARCH_URL, data=body, headers=headers, method="POST")
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except (HTTPError, URLError) as error:
            print(f"  attempt {attempt}/{retries}: {error}", file=sys.stderr)
            if attempt < retries:
                time.sleep(1.5 * attempt + random.uniform(0, 1))
    return None


def load_records():
    items = json.loads(Path("data/source/bdo-all.json").read_text(encoding="utf-8"))["items"]
    records = {}
    for record in items:
        records.setdefault(str(record.get("registration_number") or ""), record)
    return records


def pick_ids(count):
    """Record ids from the review file, spread across failure reasons."""
    path = Path("data/pf_review.md")
    if not path.exists():
        return []
    by_reason = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ") or line.startswith("| id"):
            continue
        if set(line) <= set("|-: "):  # the table's separator row
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 5 and cells[4] not in ("powód",):
            by_reason.setdefault(cells[4], []).append(cells[0])
    chosen = []
    while len(chosen) < count and any(by_reason.values()):
        for reason in list(by_reason):
            if by_reason[reason] and len(chosen) < count:
                chosen.append(by_reason[reason].pop(0))
    return chosen


def best_place(places, name, city, street):
    """Prefer a place whose address carries our city and whose name shares a word."""
    name_words = {w for w in normalize(name).split() if len(w) >= 6}
    scored = []
    for place in places:
        address = normalize(place.get("formattedAddress", ""))
        display = normalize(place.get("displayName", {}).get("text", ""))
        score = 0
        if normalize(city) and normalize(city) in address:
            score += 3
        if street and normalize(street.split()[0]) in address:
            score += 2
        if name_words & {w for w in display.split() if len(w) >= 6}:
            score += 2
        scored.append((score, place))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[0][1] if scored else None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Probe Google Places for hard records")
    parser.add_argument("--api-key", default=os.environ.get("GOOGLE_API_KEY", ""))
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--ids", default="")
    parser.add_argument("--out", default="data/google_probe.md")
    parser.add_argument("--json", dest="json_out", default="data/google_probe.json")
    args = parser.parse_args(argv)

    if not args.api_key:
        print("Set GOOGLE_API_KEY or pass --api-key.", file=sys.stderr)
        return 1

    records = load_records()
    ids = [i.strip() for i in args.ids.split(",") if i.strip()] or pick_ids(args.count)
    if not ids:
        print("No record ids (no data/pf_review.md and no --ids).", file=sys.stderr)
        return 1

    rows = []
    for rid in ids:
        record = records.get(rid)
        if not record:
            continue
        fields = parse_address_html(record.get("address_html"))
        street, city = split_street_city(fields)
        query = ", ".join(p for p in [record.get("name"), street, city, "Polska"] if p)
        result = places_search(query, args.api_key)
        places = (result or {}).get("places", []) or []
        chosen = best_place(places, record.get("name", ""), city or "", street or "")
        row = {
            "id": rid, "name": record.get("name", ""),
            "city": city, "street": street, "query": query,
            "found": bool(chosen),
            "match": (chosen or {}).get("displayName", {}).get("text"),
            "address": (chosen or {}).get("formattedAddress"),
            "phone": (chosen or {}).get("nationalPhoneNumber"),
            "website": (chosen or {}).get("websiteUri"),
            "alternatives": [p.get("displayName", {}).get("text") for p in places[1:4]],
        }
        rows.append(row)
        print(f"{rid}: phones={'y' if row['phone'] else 'n'} site={'y' if row['website'] else 'n'}"
              f" -> {row['match']!r}")
        time.sleep(random.uniform(0.5, 1.2))

    phones = sum(1 for r in rows if r["phone"])
    sites = sum(1 for r in rows if r["website"])
    lines = ["# Google Places probe", "",
             f"Records: {len(rows)} · with a phone: {phones} · with a website: {sites}.", "",
             "| id | stacja BDO | wybrany | telefon | www | adres |",
             "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append("| {id} | {name} | {match} | {phone} | {website} | {address} |".format(
            id=r["id"], name=(r["name"] or "")[:60].replace("|", "/"),
            match=(r["match"] or "-").replace("|", "/"),
            phone=r["phone"] or "-", website=r["website"] or "-",
            address=(r["address"] or "-").replace("|", "/")))
    lines += ["", "## Details"]
    for r in rows:
        lines += [f"- **{r['id']}** — query: `{r['query']}`",
                  f"  - chosen: {r['match']} — {r['address']} — {r['phone']} — {r['website']}",
                  f"  - alternatives: {', '.join(a for a in r['alternatives'] if a) or '-'}"]
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    Path(args.json_out).write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
    print(f"Wrote {args.out} and {args.json_out}: {phones}/{len(rows)} phones, "
          f"{sites}/{len(rows)} websites.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
