#!/usr/bin/env python3
"""Enrich BDO station records with a phone number and a website.

Sources, tried in order (each is skipped when its key is missing or disabled):
  1. CEIDG API v3       -- needs a bearer token; richest for phone + website
  2. GUS REGON BIR1.1   -- needs an API key; phone/email are sometimes present
  3. Panorama Firm      -- opt-in (--panoramafirm); search by name+city. WARNING:
                           their regulamin (WeNet) forbids reusing the data, so
                           bulk extraction may breach their terms / database rights
  4. OpenStreetMap Overpass -- no key; matched by name near the station coordinates

Found values are written back into the source JSON records as `phone` and
`website`, and cached in data/contact_cache.json (committed) so re-runs never
query the same record twice. Unknown values are left absent -- never invented.
Manually set `phone`/`website` fields in the source always win.

Usage:
  python3 scripts/enrich_contacts.py
      [--source-dir data/source]
      [--cache data/contact_cache.json]
      [--geocode-cache data/geocode_cache.json]
      [--ceidg-token TOKEN] [--regon-key KEY]
      [--panoramafirm] [--no-ceidg] [--no-regon] [--no-osm] [--no-diagnostics]
      [--limit N]

Keys may also come from the environment: CEIDG_TOKEN, REGON_KEY.
"""
import argparse
import hashlib
import json
import os
import random
import re
import signal
import sys
import time
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import (  # noqa: E402  (local sibling module)
    Progress, address_key, normalize, parse_address_html, split_street_city,
)

CEIDG_URL = "https://dane.biznes.gov.pl/api/ceidg/v3/firmy"
REGON_URL = "https://wyszukiwarkaregon.stat.gov.pl/wsBIR/UslugaBIRzewnPubl.svc"
REGON_NS = "http://CIS/BIR/PUBL/2014/07"
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
PANORAMAFIRM_SEARCH = "https://panoramafirm.pl/szukaj"
# Domains that are never the business's own site (directory partners/ads/social).
PF_BLOCKED = (
    "panoramafirm.pl", "favore.pl", "wenet.pl", "biznesfinder.pl", "i-host.pl",
    "netskaner", "audytseo", "googletagmanager", "google.", "facebook.com",
    "instagram.com", "youtube.com", "onet.pl", "linkedin.com", "tiktok.com",
)
UA = "stacje-demontazu-pojazdow/0.1 (admin@stacjedemontazu.pl)"
OSM_RADIUS_M = 250


# ---------- HTTP ----------

def http_get_json(url, headers, timeout=25):
    with urlopen(Request(url, headers=headers), timeout=timeout) as response:
        return json.load(response)


def http_post(url, data, headers, timeout=45, raw=False):
    with urlopen(Request(url, data=data, headers=headers, method="POST"),
                 timeout=timeout) as response:
        body = response.read()
    return body if raw else json.loads(body)


# ---------- values ----------

def normalize_website(value):
    """http(s) URL with scheme added, or None when it is not a domain."""
    if not value or not isinstance(value, str):
        return None
    url = value.strip().rstrip(".,;")
    if not url:
        return None
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    host = re.sub(r"^https?://", "", url, flags=re.I).split("/")[0]
    return url if "." in host else None


def pick(mapping, *names):
    """First non-empty string among the given case-insensitive keys."""
    lowered = {str(k).lower(): v for k, v in mapping.items()}
    for name in names:
        value = lowered.get(name.lower())
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def merge_missing(target, extra, *fields):
    for field in fields:
        if extra.get(field) and not target.get(field):
            target[field] = extra[field]


# ---------- CEIDG ----------

def ceidg_lookup(nip, token):
    """{phone, website, email, src} or {}; None when the request failed."""
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json",
               "User-Agent": UA}
    try:
        data = http_get_json(f"{CEIDG_URL}?nip={quote(nip)}", headers)
    except (HTTPError, URLError) as error:
        print(f"  CEIDG error for {nip}: {error}", file=sys.stderr)
        return None
    if isinstance(data, list):
        firms = data
    else:
        firms = data.get("firmy") or data.get("data") or []
    for firm in firms:
        flat = dict(firm)
        for value in firm.values():  # flatten one level (e.g. adresDzialalnosci)
            if isinstance(value, dict):
                flat.update(value)
        phone = pick(flat, "telefon", "phone", "tel")
        website = normalize_website(pick(flat, "www", "website", "strona", "adresWww"))
        email = pick(flat, "email", "mail")
        if phone or website:
            return {"phone": phone, "website": website, "email": email, "src": "ceidg"}
    return {}


# ---------- REGON (BIR1.1 SOAP) ----------

def _soap(action, body, session=None):
    envelope = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"'
        f' xmlns:ns="{REGON_NS}">'
        + (f'<soap:Header><wsse:sid xmlns:wsse="{REGON_NS}">{session}'
           "</wsse:sid></soap:Header>" if session else "")
        + f"<soap:Body>{body}</soap:Body></soap:Envelope>"
    ).encode("utf-8")
    headers = {
        "Content-Type": f'application/soap+xml; charset=utf-8; action="{REGON_NS}/IUslugaBIRzewnPubl/{action}"',
        "User-Agent": UA,
    }
    return http_post(REGON_URL, envelope, headers, raw=True).decode("utf-8", "replace")


_REGON = {"sid": "", "key": ""}


def regon_session(key):
    """Log in once and reuse the session id (BIR1.1 allows one session per key)."""
    if _REGON["sid"] and _REGON["key"] == key:
        return _REGON["sid"]
    login = _soap("Zaloguj", "<ns:Zaloguj><ns:pKluczUzytkownika>"
                  f"{key}</ns:pKluczUzytkownika></ns:Zaloguj>")
    match = re.search(r"<ZalogujResult>([^<]*)</ZalogujResult>", login)
    sid = match.group(1).strip() if match else ""
    _REGON.update(sid=sid, key=key)
    return sid


def regon_lookup(nip, key):
    """{phone, website, email, src} or {}; None when the request failed."""
    try:
        session = regon_session(key)
        if not session:
            print("  REGON login failed (check --regon-key)", file=sys.stderr)
            return None
        result = _soap(
            "DaneSzukajPodmioty",
            "<ns:DaneSzukajPodmioty><ns:pParametryWyszukiwania>"
            f"<ns:Nip>{nip}</ns:Nip></ns:pParametryWyszukiwania></ns:DaneSzukajPodmioty>",
            session=session)
    except (HTTPError, URLError) as error:
        _REGON["sid"] = ""  # force a fresh login next time
        print(f"  REGON error for {nip}: {error}", file=sys.stderr)
        return None

    inner = re.search(r"<DaneSzukajPodmiotyResult>(.*?)</DaneSzukajPodmiotyResult>", result, re.S)
    xml = unescape(inner.group(1)) if inner else ""
    out = {}
    phone = re.search(r"<[Tt]elefon>([^<]+)</[Tt]elefon>", xml)
    email = re.search(r"<[Ee]mail>([^<]+)</[Ee]mail>", xml)
    site = re.search(r"<[Ww]{3}>([^<]+)</[Ww]{3}>", xml)
    if phone:
        out["phone"] = phone.group(1).strip() or None
    if email:
        out["email"] = email.group(1).strip() or None
    if site:
        out["website"] = normalize_website(site.group(1))
    out = {k: v for k, v in out.items() if v}
    if out:
        out["src"] = "regon"
    return out


# ---------- OpenStreetMap Overpass ----------

def name_match(station_name, osm_name):
    """Conservative: equal normalized names, one contains the other, or a
    shared long word (>= 6 chars)."""
    a, b = normalize(station_name), normalize(osm_name)
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    return bool({w for w in a.split() if len(w) >= 6} & {w for w in b.split() if len(w) >= 6})


def osm_lookup(name, lat, lng):
    """{phone, website, src} for a name-matching element within the radius,
    else {}; None when every mirror failed."""
    query = f"[out:json][timeout:25];nwr(around:{OSM_RADIUS_M},{lat},{lng});out center tags;"
    headers = {"Content-Type": "application/x-www-form-urlencoded", "User-Agent": UA}
    data = urlencode({"data": query}).encode("utf-8")
    payload = None
    for url in OVERPASS_URLS:
        try:
            payload = http_post(url, data, headers, timeout=50)
            break
        except (HTTPError, URLError) as error:
            print(f"  Overpass {url}: {error}", file=sys.stderr)
    if payload is None:
        return None
    for element in payload.get("elements", []):
        tags = element.get("tags", {})
        if not name_match(name, tags.get("name", "")):
            continue
        phone = pick(tags, "phone", "contact:phone", "contact:mobile")
        website = normalize_website(pick(tags, "website", "contact:website", "url"))
        if phone or website:
            return {"phone": phone, "website": website, "src": "osm"}
    return {}


# ---------- Panorama Firm (opt-in; check their regulamin before using) ----------

def _pf_get(url):
    headers = {"User-Agent": UA, "Accept-Language": "pl,en;q=0.8"}
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return response.read().decode("utf-8", "replace")


# --- resilience against the anti-bot challenge (T-0006; spike T-0009) ---

CHALLENGE_MARKERS = ("potwierdź swoją tożsamość", "potwierdz swoja tozsamosc", "captcha")


def is_challenge(html):
    """True when the page is Panorama Firm's anti-bot challenge, not a result.
    The spike (T-0009) found it is ~15 KB with an empty <title> and "Potwierdź"."""
    if not html:
        return False
    low = html.lower()
    if any(marker in low for marker in CHALLENGE_MARKERS):
        return True
    return len(html) < 18000 and "<title></title>" in low


def backoff_seconds(attempt, base=1.0, factor=1.8, cap=3.0):
    """Jittered, increasing wait before retry `attempt` (1-based)."""
    delay = min(cap, base * (factor ** (attempt - 1)))
    return delay * random.uniform(0.8, 1.2)


class FetchFailed(Exception):
    """All retries were exhausted; `reason` is 'blocked' or 'fetch error'."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def fetch_with_retries(url, attempts=4):
    """GET `url`, retrying the anti-bot challenge, timeouts and HTTP errors.
    Returns the page HTML, or raises FetchFailed after every attempt fails."""
    reason = "blocked"
    for attempt in range(1, attempts + 1):
        try:
            html = _pf_get(url)
        except OSError as error:  # URLError, HTTPError, timeouts, connection errors
            reason = "fetch error"
            print(f"  fetch attempt {attempt}/{attempts}: {error}", file=sys.stderr)
        else:
            if not is_challenge(html):
                return html
            reason = "blocked"
            print(f"  fetch attempt {attempt}/{attempts}: challenge page", file=sys.stderr)
        if attempt < attempts:
            time.sleep(backoff_seconds(attempt))
    raise FetchFailed(reason)


# Generic legal-form words that dilute a directory search; the brand and the
# owner names are what actually match. Compared via normalize().
PF_STOPWORDS = {
    "przedsiebiorstwo", "przedsiebiorczosc", "handlowo", "handlowa", "handlowy",
    "uslugowo", "uslugowy", "uslugi", "produkcyjne", "produkcyjno", "firma",
    "zaklad", "spolka", "sp", "z", "o", "oo", "sc", "sj", "sk", "spj", "spk",
    "phu", "pphu", "phup", "puh", "puhp", "jawna", "komandytowa", "akcyjna",
    "ograniczona", "odpowiedzialnoscia", "serwis", "grupa", "and", "oraz",
    "pan", "prowadzacy", "dzialalnosc", "gospodarcza", "gospodarczo", "pod",
    "wielobranzowe", "transportowo", "okregowa", "stacja", "kontroli", "punkt",
}

PF_QUOTE_CHARS = "„”\"'«»"


def _pf_city(city):
    """Trim a stray house number off a BDO locality ('Przesiadłów /99' -> 'Przesiadłów')."""
    return re.sub(r"\s*[/\\-]\s*\d+\s*[a-z]?$", "", (city or "").strip(), flags=re.I).strip()


def _de_hyphenated(tokens):
    """Join tokens with spaces, turning internal hyphens into spaces too."""
    return re.sub(r"\s+", " ", " ".join(t.replace("-", " ") for t in tokens)).strip()


def _pf_queries(name):
    """Search phrases to try, most specific first. A quoted brand wins; then the
    significant words, with legal boilerplate and dynamics removed; then shorter,
    more permissive forms."""
    text = name or ""
    brand = ""
    quoted = re.search(r"[„\"'«]([^„”\"'»]+)[”\"'»]", text)
    if quoted:
        brand = re.sub(r"\s*-\s*", "-", quoted.group(1)).strip()
        brand = re.sub(r"\s+", " ", brand)

    cleaned = re.sub(r"[" + re.escape(PF_QUOTE_CHARS) + r"]", " ", text)
    tokens = []
    seen = set()
    for token in re.split(r"[\s,\.]+", cleaned):
        if len(token) < 2 or token in ("-", "--"):
            continue
        norm = normalize(token)
        if norm in PF_STOPWORDS or norm in seen:
            continue
        seen.add(norm)
        tokens.append(token)

    queries = []
    if brand:
        queries.append(brand)
    if tokens:
        queries.append(" ".join(tokens[:4]))
        queries.append(_de_hyphenated(tokens[:4]))
        queries.append(" ".join(tokens[:2]))
        queries.append(_de_hyphenated(tokens[:2]))
        queries.append(_de_hyphenated(tokens[:1]))
    if not queries:
        queries.append(re.sub(r"\s+", " ", cleaned).strip())
    out = []
    for query in queries:
        if query and query not in out:
            out.append(query)
    return out[:5]


def _pf_stem(path):
    """A listing path without Panorama Firm's trailing id code, so two cards of
    the same firm compare equal."""
    base = re.sub(r"-[a-z]{4,8}_[a-z]{3,4}\.html$", "", path)
    return re.sub(r"[^a-z0-9]", "", normalize(base))


def _pf_address_ok(company, postcode, city):
    """True / False / None: does the listing's address agree with the record?
    False only when a postcode is present on both sides and differs."""
    address = company.get("address") if isinstance(company.get("address"), dict) else {}
    listing_pc = re.sub(r"\D", "", str(address.get("postalCode") or ""))
    record_pc = re.sub(r"\D", "", str(postcode or ""))
    if listing_pc and record_pc:
        return listing_pc == record_pc
    locality = normalize(address.get("addressLocality") or "")
    if locality and city:
        norm_city = normalize(city)
        return norm_city in locality or locality in norm_city
    return None


def _pf_listing_paths(html_text):
    """Company listing paths on a search page (they always contain a comma)."""
    found = re.findall(r'href="(/[^"]*?,[^"]*?\.html)"', html_text)
    return list(dict.fromkeys(found))


def _pf_score(path, city, street):
    """How well a listing path matches our city/street (normalized)."""
    flat = normalize(re.sub(r"[/,_]", " ", path.replace(".html", "")))
    score = 0
    if normalize(city) and normalize(city) in flat:
        score += 3
    if street:
        plain = re.sub(r"^ul\.\s*", "", street, flags=re.I)
        if normalize(plain) in flat:
            score += 3
        else:
            name_only = re.sub(r"\s+\S+$", "", plain)  # drop the house number
            if name_only and normalize(name_only) in flat:
                score += 1
    return score


def _pf_company(page):
    """The LocalBusiness JSON-LD object from a listing page."""
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',
                            page, re.S | re.I):
        try:
            data = json.loads(block.strip())
        except (json.JSONDecodeError, ValueError):
            continue
        for item in (data if isinstance(data, list) else [data]):
            if isinstance(item, dict) and item.get("@type") == "LocalBusiness":
                return item
    return {}


def _pf_website(page):
    """A single external business link, or None when ambiguous."""
    candidates = []
    for match in re.finditer(r'<a\b[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>',
                             page, re.S | re.I):
        href = match.group(1)
        host = re.sub(r"^https?://", "", href, flags=re.I).split("/")[0].lower()
        if "." not in host or any(b in host for b in PF_BLOCKED):
            continue
        text = re.sub(r"<[^>]+>", " ", match.group(2))
        candidates.append((href, text))
    unique = list({href: text for href, text in candidates}.items())
    if len(unique) == 1:
        return normalize_website(unique[0][0])
    preferred = [href for href, text in unique if re.search(r"www|strona", text, re.I)]
    return normalize_website(preferred[0]) if len(preferred) == 1 else None


# ---------- diagnostics (T-0005) ----------

def _md(text):
    """Escape a value for a one-line Markdown table cell."""
    return str(text or "").replace("|", "\\|").replace("\n", " ").strip()


class Diagnostics:
    """Evidence for Panorama Firm lookups that failed or were ambiguous.

    Saves the fetched HTML under <dir>/<id>/ and one row per case for the review
    file. HTML snapshots are gitignored; the review file is committed.
    """

    def __init__(self, directory, review_path):
        self.dir = Path(directory)
        self.review_path = Path(review_path)
        self.rows = []

    def record(self, case, reason, url, html=None, page_name="search"):
        if html is not None:
            folder = self.dir / str(case.get("id") or "unknown")
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{page_name}.html").write_text(html, encoding="utf-8")
        self.rows.append({**case, "reason": reason, "url": url})

    def write_review(self):
        lines = ["# Panorama Firm review", "",
                 f"Lookups that failed or were ambiguous: {len(self.rows)}."]
        if self.rows:
            lines += ["", "| id | nazwa | miasto | ulica | powód | url |",
                      "| --- | --- | --- | --- | --- | --- |"]
            for row in self.rows:
                lines.append("| {} | {} | {} | {} | {} | {} |".format(
                    _md(row.get("id")), _md(row.get("name")), _md(row.get("city")),
                    _md(row.get("street")), _md(row.get("reason")), _md(row.get("url"))))
        self.review_path.parent.mkdir(parents=True, exist_ok=True)
        self.review_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def panoramafirm_lookup(name, city, street, postcode=None, diag=None, case=None):
    """{phone, website, email, src} from Panorama Firm, or {}; None on failure.
    Opt-in only: bulk reuse is forbidden by their regulamin.
    `diag` (a Diagnostics, or None) records every failure and ambiguity."""
    city = _pf_city(city)
    if not name or not city:
        return {}
    last_search = None
    saw_candidate = False
    for what in _pf_queries(name):
        search_url = f"{PANORAMAFIRM_SEARCH}?{urlencode({'what': what, 'where': city})}"
        try:
            search_page = fetch_with_retries(search_url)
        except FetchFailed as failure:
            print(f"  Panorama Firm search failed for '{name}': {failure.reason}",
                  file=sys.stderr)
            if diag:
                diag.record(case or {}, failure.reason, search_url)
            return None
        last_search = (search_url, search_page)
        scored = [(_pf_score(path, city, street), path)
                  for path in _pf_listing_paths(search_page)]
        scored = [(score, path) for score, path in scored if score >= 3]
        if not scored:
            time.sleep(random.uniform(0.4, 1.0))
            continue

        saw_candidate = True
        scored.sort(reverse=True)
        tied = [path for score, path in scored if score == scored[0][0]]
        if len(tied) > 1 and len({_pf_stem(path) for path in tied}) > 1:
            if diag:
                diag.record(case or {}, "ambiguous", search_url, html=search_page)
            return {}  # different firms at one address: do not guess

        url = "https://panoramafirm.pl" + quote(tied[0], safe="/,._-~()")
        time.sleep(random.uniform(0.4, 1.0))
        try:
            page = fetch_with_retries(url)
        except FetchFailed as failure:
            print(f"  Panorama Firm listing failed for '{name}': {failure.reason}",
                  file=sys.stderr)
            if diag:
                diag.record(case or {}, failure.reason, url)
            return None

        company = _pf_company(page)
        if _pf_address_ok(company, postcode, city) is False:
            if diag:
                diag.record(case or {}, "address mismatch", url, html=page, page_name="listing")
            continue  # wrong firm: try the next query

        out = {}
        phone = pick(company, "telephone")
        email = pick(company, "email")
        if phone:
            out["phone"] = phone
        if email:
            out["email"] = email
        website = _pf_website(page)
        if website:
            out["website"] = website
        if out:
            out["src"] = "panoramafirm"
        if diag and not (out.get("phone") or out.get("website")):
            diag.record(case or {}, "no contact", url, html=page, page_name="listing")
        return out

    if diag and last_search and not saw_candidate:
        diag.record(case or {}, "no results", last_search[0], html=last_search[1])
    return {}


# ---------- records ----------

def record_id(record):
    registration = record.get("registration_number")
    if registration:
        return str(registration).strip()
    return hashlib.sha1(normalize(record.get("name")).encode("utf-8")).hexdigest()[:12]


def manual_contacts(record):
    return {
        "phone": (record.get("phone") or "").strip() or None,
        "website": normalize_website(record.get("website")),
    }


def collect_jobs(source_dir):
    """Returns (sources, jobs): sources maps path -> (wrapper, items) so the
    edited dicts can be written back; jobs is [(path, record)]."""
    sources = {}
    jobs = []
    for path in sorted(Path(source_dir).glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        wrapper = data if isinstance(data, dict) else None
        items = data.get("items", []) if wrapper is not None else data
        sources[path] = (wrapper, items)
        for item in items:
            jobs.append((path, item))
    return sources, jobs


def needs_osm_fill(contacts):
    """True when a cached record still has no contact and OSM has not been tried."""
    contacts = contacts or {}
    return (not (contacts.get("phone") or contacts.get("website"))
            and not contacts.get("_osm_checked"))


def needs_register_fill(contacts):
    """True when a cached record still has no contact and the registers were not tried."""
    contacts = contacts or {}
    return (not (contacts.get("phone") or contacts.get("website"))
            and not contacts.get("_reg_checked"))


def register_contacts(record, use_ceidg, use_regon, ceidg_token, regon_key, nip_memo):
    """CEIDG then REGON for the record's NIP. Returns (result, answered):
    result is {phone, website, email, src}; answered is True when a register
    replied (even with no contact), False when every enabled one failed."""
    nip = str(record.get("nip") or "").strip()
    if not nip:
        return {}, False
    if nip in nip_memo:
        return nip_memo[nip], True
    result = {}
    answered = False
    if use_ceidg:
        ceidg = ceidg_lookup(nip, ceidg_token)
        answered = answered or ceidg is not None
        if ceidg:
            result.update({k: v for k, v in ceidg.items() if v})
    if use_regon and not (result.get("phone") or result.get("website")):
        regon = regon_lookup(nip, regon_key)
        answered = answered or regon is not None
        if regon:
            merge_missing(result, regon, "phone", "website", "email", "src")
    nip_memo[nip] = result
    return result, answered


def lookup_contacts(record, args, use_ceidg, use_regon, use_pf, use_osm, geocodes, nip_memo,
                    diag=None):
    contacts = {}
    nip = str(record.get("nip") or "").strip()
    if nip and (use_ceidg or use_regon):
        result, _ = register_contacts(record, use_ceidg, use_regon,
                                      args.ceidg_token, args.regon_key, nip_memo)
        contacts.update(result)

    fields = None
    if (use_pf or use_osm) and not (contacts.get("phone") and contacts.get("website")):
        parsed = parse_address_html(record.get("address_html"))
        street, city = split_street_city(parsed)
        fields = {**parsed, "street": street, "city": city}

    if use_pf and fields and not (contacts.get("phone") and contacts.get("website")):
        case = {"id": record_id(record), "name": record.get("name", ""),
                "city": fields.get("city"), "street": fields.get("street")}
        pf = panoramafirm_lookup(record.get("name", ""), fields.get("city"),
                                 fields.get("street"), postcode=fields.get("postcode"),
                                 diag=diag, case=case)
        if pf:
            merge_missing(contacts, pf, "phone", "website", "email", "src")

    if use_osm and fields and not (contacts.get("phone") and contacts.get("website")):
        coords = geocodes.get(address_key(fields))
        if coords:
            osm = osm_lookup(record.get("name", ""), coords["lat"], coords["lng"])
            if osm:
                merge_missing(contacts, osm, "phone", "website", "src")

    return {k: v for k, v in contacts.items() if v}


def write_cache(path, cache):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Enrich BDO records with phone + website")
    parser.add_argument("--source-dir", default="data/source")
    parser.add_argument("--cache", default="data/contact_cache.json")
    parser.add_argument("--geocode-cache", default="data/geocode_cache.json")
    parser.add_argument("--ceidg-token", default=os.environ.get("CEIDG_TOKEN", ""))
    parser.add_argument("--regon-key", default=os.environ.get("REGON_KEY", ""))
    parser.add_argument("--no-ceidg", action="store_true")
    parser.add_argument("--no-regon", action="store_true")
    parser.add_argument("--no-osm", action="store_true")
    parser.add_argument("--panoramafirm", action="store_true",
                        help="also query panoramafirm.pl (WARNING: their regulamin "
                             "forbids reusing the data; off by default)")
    parser.add_argument("--no-diagnostics", action="store_true",
                        help="do not save HTML snapshots or the review file")
    parser.add_argument("--diagnostics-dir", default="data/pf_diagnostics")
    parser.add_argument("--review", default="data/pf_review.md")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--fill-osm", action="store_true",
                        help="only fill missing contacts from OpenStreetMap (no Panorama Firm)")
    parser.add_argument("--fill-registers", action="store_true",
                        help="only fill missing contacts from CEIDG/REGON (needs a token/key)")
    parser.add_argument("--checkpoint", type=int, default=25,
                        help="write the cache every N records, so a stop can resume")
    parser.add_argument("--min-delay", type=float, default=0.3)
    parser.add_argument("--max-delay", type=float, default=0.9)
    args = parser.parse_args(argv)

    use_ceidg = bool(args.ceidg_token) and not args.no_ceidg
    use_regon = bool(args.regon_key) and not args.no_regon
    use_osm = not args.no_osm
    use_pf = args.panoramafirm
    if args.fill_osm:  # a fill pass: OSM only, never re-query Panorama Firm
        use_ceidg = use_regon = use_pf = False
        use_osm = True
    if args.fill_registers:  # a fill pass: CEIDG/REGON only
        use_pf = False
        use_osm = False
    if not (use_ceidg or use_regon or use_osm or use_pf):
        print("No source enabled: pass --ceidg-token / --regon-key, or keep OSM on.")
        return 1
    if use_pf:
        print("WARNING: Panorama Firm bulk reuse is forbidden by their regulamin "
              "(rejestr-bdo / WeNet). Use only if you accept that risk.", file=sys.stderr)
    diagnostics = (Diagnostics(args.diagnostics_dir, args.review)
                   if use_pf and not args.no_diagnostics else None)

    cache_path = Path(args.cache)
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    geo_path = Path(args.geocode_cache)
    geocodes = json.loads(geo_path.read_text(encoding="utf-8")) if geo_path.exists() else {}

    sources, jobs = collect_jobs(args.source_dir)
    if args.limit:
        jobs = jobs[:args.limit]
    if not jobs:
        print(f"No source JSON files in {args.source_dir}.")
        return 1

    progress = Progress(len(jobs))
    print(f"Enriching {len(jobs)} records (CEIDG {'on' if use_ceidg else 'off'}, "
          f"REGON {'on' if use_regon else 'off'}, Panorama Firm {'on' if use_pf else 'off'}, "
          f"OSM {'on' if use_osm else 'off'})…", file=sys.stderr)

    nip_memo = {}
    dirty = set()
    found = sum(1 for v in cache.values() if v and (v.get("phone") or v.get("website")))
    stop = {"requested": False}

    def request_stop(signum, frame):  # noqa: ARG001
        stop["requested"] = True
        print("\nStopping after the current record…", file=sys.stderr)

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    processed = 0
    for path, record in jobs:
        if stop["requested"]:
            break
        key = record_id(record)
        have = manual_contacts(record)

        if key in cache:
            contacts = dict(cache[key] or {})
        elif have["phone"] and have["website"]:
            contacts = {}  # already complete by hand, nothing to query
        else:
            contacts = lookup_contacts(record, args, use_ceidg, use_regon, use_pf,
                                       use_osm, geocodes, nip_memo, diag=diagnostics)
            cache[key] = contacts or None
            if contacts:
                found += 1
            time.sleep(random.uniform(args.min_delay, args.max_delay))  # jitter

        if args.fill_osm and needs_osm_fill(contacts):
            parsed = parse_address_html(record.get("address_html"))
            street, city = split_street_city(parsed)
            coords = geocodes.get(address_key({**parsed, "street": street, "city": city}))
            contacts = dict(contacts or {})
            osm = osm_lookup(record.get("name", ""), coords["lat"], coords["lng"]) if coords else None
            if osm:
                merge_missing(contacts, osm, "phone", "website", "src")
            if coords and osm is not None:  # a definitive answer scales to mark
                contacts["_osm_checked"] = True
                cache[key] = contacts
                if contacts.get("phone") or contacts.get("website"):
                    found += 1
            time.sleep(random.uniform(args.min_delay, args.max_delay))

        if args.fill_registers and needs_register_fill(contacts):
            contacts = dict(contacts or {})
            result, answered = register_contacts(record, use_ceidg, use_regon,
                                                 args.ceidg_token, args.regon_key, nip_memo)
            if result:
                merge_missing(contacts, result, "phone", "website", "email", "src")
            if answered:  # a register replied: safe to mark, even with no contact
                contacts["_reg_checked"] = True
                cache[key] = contacts
                if contacts.get("phone") or contacts.get("website"):
                    found += 1
            time.sleep(random.uniform(args.min_delay, args.max_delay))

        merge_missing(contacts, have, "phone", "website")  # manual values win
        for field in ("phone", "website"):
            value = contacts.get(field)
            if value and record.get(field) != value:
                record[field] = value
                dirty.add(path)
        progress.update(f"{found} records with contacts")
        processed += 1
        if args.checkpoint and processed % args.checkpoint == 0:
            write_cache(cache_path, cache)  # keep progress on a stop
    progress.finish()
    if _REGON["sid"]:  # close the shared session politely
        try:
            _soap("Wyloguj", f"<ns:Wyloguj><ns:pIdSesji>{_REGON['sid']}</ns:pIdSesji></ns:Wyloguj>")
        except OSError:
            pass
        _REGON["sid"] = ""
    if diagnostics:
        diagnostics.write_review()
        print(f"Panorama Firm review: {len(diagnostics.rows)} cases -> {args.review}")

    for path in sorted(dirty):
        wrapper, items = sources[path]  # the same dicts we edited in memory
        payload = {**wrapper, "items": items} if wrapper is not None else items
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    write_cache(cache_path, cache)
    phones = sum(1 for v in cache.values() if v and v.get("phone"))
    sites = sum(1 for v in cache.values() if v and v.get("website"))
    print(f"Cached {len(cache)} records: {phones} with phone, {sites} with website.")
    print(f"Updated source files: {len(dirty)}; cache: {cache_path}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
