#!/usr/bin/env python3
"""Fetch every page of the BDO register search and save one combined JSON.

The register exposes a JSON POST endpoint, one page per request. This script
walks the pages with a random delay (jitter) between requests, then writes all
records into a single file that scripts/build_data.py can consume.

Usage:
  python3 scripts/fetch_bdo.py [--output data/source/bdo-all.json]

Standard library only.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL = "https://rejestr-bdo.mos.gov.pl/Dictionary/Application/Search"
BODY = {
    "placeType": "residenceOrBusinessAddress",
    "wasteProcesses": [],
    "wasteCodes": [],
    "tables": ["ActivityScope3Table3"],
}
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/plain, */*",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120 Safari/537.36",
}


def fetch_page(page, retries=3):
    """POST the search for one page. Returns the parsed JSON or None."""
    body = json.dumps({**BODY, "pageNumber": str(page)}).encode("utf-8")
    for attempt in range(1, retries + 1):
        try:
            request = Request(URL, data=body, headers=HEADERS, method="POST")
            with urlopen(request, timeout=30) as response:
                return json.load(response)
        except (HTTPError, URLError, json.JSONDecodeError) as error:
            print(f"  page {page}, attempt {attempt}: {error}", file=sys.stderr)
            if attempt < retries:
                time.sleep(2 * attempt)  # small backoff before retrying
    return None


def main():
    parser = argparse.ArgumentParser(description="Fetch the full BDO register as JSON")
    parser.add_argument("--output", default="data/source/bdo-all.json")
    parser.add_argument("--min-delay", type=float, default=0.8, help="min jitter seconds")
    parser.add_argument("--max-delay", type=float, default=2.5, help="max jitter seconds")
    args = parser.parse_args()

    items = []
    meta = {}
    total_pages = None
    page = 1

    while total_pages is None or page <= total_pages:
        data = fetch_page(page)
        if data is None:
            print(f"Stopped at page {page}.", file=sys.stderr)
            break
        if total_pages is None:
            total_pages = data.get("totalPages", 1)
            meta = {key: data.get(key)
                    for key in ("totalResultNumber", "totalPages", "pageSize")}
        batch = data.get("items", [])
        items.extend(batch)
        print(f"page {page}/{total_pages}: {len(batch)} records (total {len(items)})")
        page += 1
        if page <= total_pages:
            time.sleep(random.uniform(args.min_delay, args.max_delay))  # jitter

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({**meta, "items": items}, ensure_ascii=False),
                      encoding="utf-8")
    print(f"Wrote {output} ({len(items)} records).")


if __name__ == "__main__":
    main()
