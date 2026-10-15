#!/usr/bin/env python3
"""Build data/stations.json from BDO register JSON exports.

Input: one or more JSON files (each a paginated BDO API response with an
"items" array, or a bare array). Every record carries at least:
  name, registration_number, address_html
and optionally (for hand-added data):
  phone, website, hours  (7 strings, Monday..Sunday), src

Phone/website may also come from data/contact_cache.json (written by
enrich_contacts.py), keyed by registration_number.

Steps
  1. Parse address_html into {kraj, woj, powiat, gmina, city, street, postcode}.
  2. Normalize names/streets/cities; split "village + number" into street/city.
  3. Map the voivodeship text onto the canonical 16-name list.
  4. Geocode each unique address with Nominatim (1 req/s, cached in the
     committed geocode cache) unless --no-geocode.
  5. Dedupe (name + address), validate, write data/stations.json + data/report.md.

Usage:
  python3 scripts/build_data.py [FILE ...]
  python3 scripts/build_data.py                 # all data/source/*.json
      [--output data/stations.json]
      [--cache data/geocode_cache.json]
      [--no-geocode]                           # offline: use cache only

Nominatim policy: max 1 request per second and a descriptive User-Agent with a
real contact address (--user-agent).
"""
import argparse
import hashlib
import json
import re
import sys
import time
import unicodedata
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

WOJ = [
    "dolnośląskie", "kujawsko-pomorskie", "lubelskie", "lubuskie", "łódzkie",
    "małopolskie", "mazowieckie", "opolskie", "podkarpackie", "podlaskie",
    "pomorskie", "śląskie", "świętokrzyskie", "warmińsko-mazurskie",
    "wielkopolskie", "zachodniopomorskie",
]

NOMINATIM = "https://nominatim.openstreetmap.org/search"
NOMINATIM_DELAY_S = 1.1  # >= 1 s per request, per usage policy
POLAND_BBOX = (49.0, 14.1, 54.9, 24.2)  # lat_min, lng_min, lat_max, lng_max
POSTCODE_RE = re.compile(r"^\d{2}-\d{3}$")

# Nominatim result addresstypes that mean "we only found the locality,
# not the street/house". Flagged in the report as low-precision geocodes.
LOW_PRECISION_TYPES = {
    "city", "town", "village", "hamlet", "municipality", "locality",
    "county", "state", "suburb", "neighbourhood",
}

FIELD_LABELS = {
    "kraj": "kraj",
    "wojewodztwo": "woj",
    "powiat": "powiat",
    "gmina": "gmina",
    "miejscowosc": "city",
    "ulica": "street",
    "ul": "street",
    "kodpocztowy": "postcode",
}


# ---------- Text helpers ----------

def normalize(text):
    """Lowercase, strip Polish diacritics (ł -> l), collapse whitespace."""
    text = (text or "").lower().replace("ł", "l")
    out = []
    for ch in unicodedata.normalize("NFD", text):
        if unicodedata.category(ch) != "Mn":
            out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def clean_value(text):
    """Leftover tags, surrounding commas/space, repeated whitespace."""
    text = re.sub(r"<[^>]+>", "", text or "")
    return re.sub(r"\s+", " ", text.strip().strip(",")).strip()


def normalize_phone(value):
    """Digits only, keep a leading +48 when the number is national."""
    if not value:
        return None
    digits = re.sub(r"\D", "", str(value))
    if digits.startswith("48") and len(digits) == 11:
        return "+" + digits
    return digits or None


# ---------- Address parsing ----------

def parse_address_html(html):
    """Parse the BDO <b>Label</b>: Value, <b>Label</b>: Value HTML."""
    if not html:
        return {}
    # Split on "<b>label</b>"; the colon may sit inside or after </b>.
    tokens = re.split(r"<b>\s*([^<]+?)\s*</b>\s*:?", html)
    fields = {}
    for i in range(1, len(tokens), 2):
        label = re.sub(r"[^a-ząćęłńóśźż]", "", normalize(tokens[i]))
        key = FIELD_LABELS.get(label)
        if not key or i + 1 >= len(tokens):
            continue
        value = clean_value(tokens[i + 1])
        if value and key not in fields:
            fields[key] = value
    return fields


def split_street_city(fields):
    """Rural records put the house number in 'Miejscowość' and use '-' for the
    street. When there is no street, move "village 12" into street and keep
    the village name as city. Returns (street, city)."""
    street = fields.get("street")
    city = clean_value(fields.get("city"))
    if street and re.fullmatch(r"-\s*[0-9]*", street):
        street = None  # "-", "- -", "- 4": no street name
    if street is None and city:
        match = re.match(r"^(.*?)\s+(\d+[A-Za-z]?)$", city)
        if match and match.group(1).strip():
            street = city
            city = match.group(1).strip()
    return street, city


def address_key(fields):
    """Stable, diacritic-free key for dedupe and the geocode cache."""
    parts = [
        fields.get("street"), fields.get("postcode"), fields.get("city"),
        fields.get("woj"), fields.get("powiat"),
    ]
    return normalize(" ".join(p for p in parts if p and p not in ("-", "- -")))


# ---------- Voivodeship ----------

def woj_index(woj_text):
    key = normalize(woj_text)
    for i, name in enumerate(WOJ):
        if normalize(name) == key:
            return i
    return -1


# ---------- Geocoding ----------

def build_query(fields):
    parts = [fields.get("street")]
    postcode = fields.get("postcode") or ""
    city = fields.get("city") or ""
    place = f"{postcode} {city}".strip()
    if place:
        parts.append(place)
    return ", ".join(p for p in parts if p)


def geocode(address, cache, use_network, report, user_agent):
    """Returns (lat, lng) or (None, None). Caches every result."""
    key = address_key(address)
    if key in cache:
        report["cache_hits"] += 1
        hit = cache[key]
        return (hit["lat"], hit["lng"]) if hit else (None, None)

    result = None
    if use_network:
        query = build_query(address)
        if query:
            result = nominatim(query, user_agent)
            report["net_geocodes"] += 1
        time.sleep(NOMINATIM_DELAY_S)

    if result:
        cache[key] = {"lat": float(result["lat"]), "lng": float(result["lon"]),
                      "type": result.get("addresstype")}
        if result.get("addresstype") in LOW_PRECISION_TYPES:
            report["low_precision"].append(address)
    else:
        cache[key] = None
        report["geocode_failed"].append(address)
    return (cache[key]["lat"], cache[key]["lng"]) if cache[key] else (None, None)


def nominatim(query, user_agent):
    params = urlencode({
        "q": query, "format": "jsonv2", "countrycodes": "pl",
        "limit": "1", "accept-language": "pl",
    })
    request = Request(f"{NOMINATIM}?{params}",
                      headers={"User-Agent": user_agent})
    try:
        with urlopen(request, timeout=25) as response:
            rows = json.load(response)
    except (HTTPError, URLError) as error:
        print(f"  nominatim error for '{query}': {error}", file=sys.stderr)
        return None
    return rows[0] if rows else None


# ---------- Record conversion ----------

def stable_id(registration_number, name, key):
    if registration_number:
        return str(registration_number).strip()
    digest = hashlib.sha1(f"{normalize(name)}|{key}".encode("utf-8")).hexdigest()
    return digest[:12]


def validate_hours(hours):
    """Accept a 7-element list of day strings; otherwise None."""
    if not isinstance(hours, list) or len(hours) != 7:
        return None
    if not all(isinstance(day, str) for day in hours):
        return None
    return hours


def normalize_postcode(value):
    value = clean_value(value)
    return value if POSTCODE_RE.match(value) else None


def normalize_website(value):
    """http(s) URL with the scheme added, or None."""
    if not value or not isinstance(value, str):
        return None
    url = value.strip().rstrip(".,;")
    if not url:
        return None
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    return url


def contact_id(record):
    """Key into data/contact_cache.json: same as enrich_contacts.record_id."""
    registration = record.get("registration_number")
    if registration:
        return str(registration).strip()
    return hashlib.sha1(normalize(record.get("name")).encode("utf-8")).hexdigest()[:12]


def merge_contact(manual, record, contacts):
    """Manual values win over the record and the scraped cache. Returns
    (phone, website, src)."""
    manual = manual or {}
    phone = normalize_phone(manual.get("phone") or record.get("phone")
                            or contacts.get("phone"))
    website = normalize_website(manual.get("website") or record.get("website")
                                or contacts.get("website"))
    src = "manual" if (manual.get("phone") or manual.get("website")) else (record.get("src") or "bdo")
    return phone, website, src


DAY_CLOSED_WORDS = {"", "-", "x", "nieczynne", "zamkniete", "zamknięte", "wolne", "closed"}
DAY_ALL_DAY = {"24", "24h", "calodobowo", "całodobowo", "cala doba"}


def normalize_day_hours(text):
    """One day's hours -> 'HHMM-HHMM[,HHMM-HHMM]' or '' (closed); None if unparseable.
    Accepts '8-16', '8:00-16:00', '8-12,13-16', '24h', 'nieczynne'."""
    if text is None:
        return None
    value = re.sub(r"\s+", " ", str(text).strip().lower())
    if value in DAY_CLOSED_WORDS:
        return ""
    if value in DAY_ALL_DAY:
        return "0000-2400"
    ranges = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        match = re.fullmatch(r"(\d{1,2})(?::?(\d{2}))?\s*[-–]\s*(\d{1,2})(?::?(\d{2}))?", part)
        if not match:
            return None
        h1, m1, h2, m2 = match.group(1), match.group(2), match.group(3), match.group(4)
        if int(h1) > 24 or int(h2) > 24 or int(m1 or 0) > 59 or int(m2 or 0) > 59:
            return None
        ranges.append(f"{int(h1):02d}{int(m1 or 0):02d}-{int(h2):02d}{int(m2 or 0):02d}")
    return ",".join(ranges) if ranges else ""


def pretty_day(text):
    """'0800-1600' -> '8:00-16:00'; '' -> ''."""
    if not text:
        return ""
    out = []
    for part in text.split(","):
        start, _, end = part.partition("-")
        out.append(f"{int(start) // 100}:{int(start) % 100:02d}-{int(end) // 100}:{int(end) % 100:02d}")
    return ", ".join(out)


def merge_hours(manual, record):
    """Manual hours win; returns a 7-element list or None."""
    hours = (manual or {}).get("hours")
    if isinstance(hours, list) and len(hours) == 7 and all(isinstance(d, str) for d in hours):
        return hours
    return validate_hours(record.get("hours"))


def to_row(record, cache, use_network, report, user_agent, contacts, manual=None):
    """Returns a stations.json row or None (record skipped)."""
    name = clean_value(record.get("name"))
    if not name:
        return None
    fields = parse_address_html(record.get("address_html"))
    street, city = split_street_city(fields)
    fields.update(street=street, city=city)

    postcode = normalize_postcode(fields.get("postcode"))
    if postcode is None and fields.get("postcode"):
        report["bad_postcodes"].append(fields.get("postcode"))
    fields["postcode"] = postcode

    if not fields.get("city"):
        report["no_city"].append(name)
        return None

    woj = woj_index(fields.get("woj"))
    if woj < 0:
        report["bad_woj"].append(name)
        return None

    lat, lng = geocode(fields, cache, use_network, report, user_agent)
    if lat is None or lng is None or not (POLAND_BBOX[0] <= lat <= POLAND_BBOX[2]
                                    and POLAND_BBOX[1] <= lng <= POLAND_BBOX[3]):
        return None  # not geocodable -> cannot place on the map, skip

    key = address_key(fields)
    phone, website, src = merge_contact(manual, record, contacts)
    return [
        stable_id(record.get("registration_number"), name, key),
        round(lat, 5), round(lng, 5), woj, name,
        fields.get("street"), fields.get("postcode"), fields.get("city"),
        phone,
        merge_hours(manual, record),
        src,
        website,
    ]


# ---------- I/O ----------

def load_records(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return data.get("items", [])
    if isinstance(data, list):
        return data
    return []


def collect_sources(args):
    paths = list(args.sources)
    if not paths:
        source_dir = Path(args.source_dir)
        paths = sorted(source_dir.glob("*.json"))
    for p in list(paths):
        path = Path(p)
        if path.is_dir():
            paths.remove(path)
            paths.extend(sorted(path.glob("*.json")))
    return paths


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def format_duration(seconds):
    seconds = max(0, int(seconds))
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


class Progress:
    """Single-line progress with elapsed time and ETA, written to stderr."""

    def __init__(self, total):
        self.total = total
        self.done = 0
        self.start = time.monotonic()

    def update(self, extra=""):
        self.done += 1
        elapsed = time.monotonic() - self.start
        rate = self.done / elapsed if elapsed else 0
        eta = (self.total - self.done) / rate if rate else 0
        line = (f"[{self.done}/{self.total}] "
                f"elapsed {format_duration(elapsed)} | ETA {format_duration(eta)}"
                f"{' | ' + extra if extra else ''}")
        if sys.stderr.isatty():
            print(f"\r{line:<80}", end="", file=sys.stderr, flush=True)
        elif self.done % 25 == 0 or self.done == self.total:
            print(line, file=sys.stderr, flush=True)

    def finish(self):
        if sys.stderr.isatty() and self.done:
            print("\r" + " " * 80 + "\r", end="", file=sys.stderr, flush=True)


# ---------- Main ----------

def main(argv=None):
    parser = argparse.ArgumentParser(description="Build data/stations.json from BDO exports")
    parser.add_argument("sources", nargs="*", help="JSON file(s); default: all data/source/*.json")
    parser.add_argument("--source-dir", default="data/source", help="directory with raw JSON files")
    parser.add_argument("--output", default="data/stations.json")
    parser.add_argument("--cache", default="data/geocode_cache.json")
    parser.add_argument("--contacts", default="data/contact_cache.json",
                        help="phone/website cache written by enrich_contacts.py")
    parser.add_argument("--manual", default="data/manual_contacts.json",
                        help="hand-entered contacts (scripts/manual_ui.py); win over scraped")
    parser.add_argument("--no-geocode", action="store_true", help="use the cache only, no network")
    parser.add_argument("--user-agent",
                        default="stacje-demontazu-pojazdow/0.1 (admin@stacjedemontazu.pl)",
                        help="Nominatim User-Agent (must include a real contact address)")
    args = parser.parse_args(argv)

    cache_path = Path(args.cache)
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    contacts_path = Path(args.contacts)
    contacts = (json.loads(contacts_path.read_text(encoding="utf-8"))
                if contacts_path.exists() else {})
    manual_path = Path(args.manual)
    manual = (json.loads(manual_path.read_text(encoding="utf-8"))
              if manual_path.exists() else {})

    sources = collect_sources(args)
    if not sources:
        print("No source JSON files found. Put BDO exports in data/source/.")
        return 1

    report = {
        "records_read": 0, "records_kept": 0, "records_skipped": 0,
        "deduped": 0, "per_woj": [0] * len(WOJ),
        "geocode_failed": [], "low_precision": [], "no_city": [],
        "bad_woj": [], "bad_postcodes": [], "missing_phones": 0,
        "missing_websites": 0, "net_geocodes": 0, "cache_hits": 0,
    }

    records = [record for source in sources for record in load_records(source)]
    progress = Progress(len(records))
    print(f"Processing {len(records)} records from {len(sources)} file(s)…",
          file=sys.stderr)

    rows = []
    seen_keys = set()
    seen_ids = set()
    for record in records:
        report["records_read"] += 1
        row = to_row(record, cache, args.no_geocode is False, report, args.user_agent,
                     contacts.get(contact_id(record)) or {},
                     manual.get(contact_id(record)) or {})
        progress.update(f"geo {report['net_geocodes']} net, {report['cache_hits']} cached")
        if row is None:
            report["records_skipped"] += 1
            continue
        key = normalize(f"{row[4]}|{row[5]}|{row[7]}")
        if key in seen_keys:
            report["deduped"] += 1
            continue
        if row[0] in seen_ids:
            print(f"  duplicate id {row[0]} ({row[4]}); keeping first", file=sys.stderr)
            report["deduped"] += 1
            continue
        seen_keys.add(key)
        seen_ids.add(row[0])
        report["per_woj"][row[3]] += 1
        if row[8] is None:
            report["missing_phones"] += 1
        if row[11] is None:
            report["missing_websites"] += 1
        rows.append(row)
    progress.finish()

    rows.sort(key=lambda r: (r[3], normalize(r[4])))
    write_json(cache_path, cache)
    write_json(args.output, {
        "v": 2,
        "updated": date.today().isoformat(),
        "woj": WOJ,
        "s": rows,
    })

    report["records_kept"] = len(rows)
    write_report(args.output, report)
    print(f"Read {report['records_read']}, kept {report['records_kept']}, "
          f"skipped {report['records_skipped']}, deduped {report['deduped']}.")
    print(f"Wrote {args.output} (geocodes: {len(cache)} in cache).")
    return 0


def write_report(output, report):
    lines = [f"# Data report ({date.today().isoformat()})", ""]
    lines.append(f"Records read: {report['records_read']}, kept: {report['records_kept']}, "
                 f"skipped: {report['records_skipped']}, deduped: {report['deduped']}.")
    lines.append("")
    lines.append("## Per voivodeship")
    for i, name in enumerate(WOJ):
        if report["per_woj"][i]:
            lines.append(f"- {name.title()}: {report['per_woj'][i]}")
    if report["missing_phones"]:
        lines.append(f"- no phone: {report['missing_phones']}")
    if report["missing_websites"]:
        lines.append(f"- no website: {report['missing_websites']}")
    lines.append("")
    if report["geocode_failed"]:
        lines.append("## Geocoding failures")
        for address in report["geocode_failed"]:
            lines.append(f"- {address_key(address)}")
        lines.append("")
    if report["low_precision"]:
        lines.append("## Low-precision geocodes (locality only, verify manually)")
        for address in report["low_precision"]:
            lines.append(f"- {address_key(address)}")
        lines.append("")
    if report["no_city"]:
        lines.append("## Missing locality")
        for name in report["no_city"]:
            lines.append(f"- {name}")
        lines.append("")
    if report["bad_woj"]:
        lines.append("## Unrecognized voivodeship")
        for name in report["bad_woj"]:
            lines.append(f"- {name}")
        lines.append("")
    if report["bad_postcodes"]:
        lines.append("## Invalid postcodes (kept as null)")
        for value in report["bad_postcodes"]:
            lines.append(f"- {value}")
    Path(output).with_name("report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())