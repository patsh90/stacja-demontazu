#!/usr/bin/env python3
"""Export the station dataset as CSV for external refinement.

Writes <out>/stations.csv: every shipped station with its address, current contact fields,
opening hours and what is still missing. See <out>/README.md for the explanation.

Usage:
  uv run --no-project python3 scripts/export_agent.py [--out export_agent]
"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import pretty_day  # noqa: E402

HEADER = [
    "id", "nip", "name", "street", "postcode", "city", "voivodeship", "lat", "lng",
    "phone", "website",
    "hours_known", "hours_mon", "hours_tue", "hours_wed", "hours_thu", "hours_fri",
    "hours_sat", "hours_sun",
    "src", "has_phone", "has_website", "has_hours", "missing",
]
DAY_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def hours_cells(hours):
    """Seven display cells and a known/unknown flag."""
    if not (isinstance(hours, list) and len(hours) == 7):
        return ["", "", "", "", "", "", ""], "no"
    return [(pretty_day(day) if day else "nieczynne") for day in hours], "yes"


def load_nips():
    path = Path("data/source/bdo-all.json")
    if not path.exists():
        return {}
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    return {str(i.get("registration_number") or ""): (i.get("nip") or "") for i in items}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export stations.csv for refinement")
    parser.add_argument("--stations", default="data/stations.json")
    parser.add_argument("--out", default="export_agent")
    args = parser.parse_args(argv)

    data = json.loads(Path(args.stations).read_text(encoding="utf-8"))
    woj_names = data.get("woj", [])
    nips = load_nips()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "stations.csv"

    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        for row in data.get("s", []):
            row = list(row) + [None] * 12
            (rid, lat, lng, woj, name, street, postcode, city,
             phone, hours, src, website) = row[:12]
            cells, known = hours_cells(hours)
            woj_name = woj_names[woj].capitalize() if isinstance(woj, int) and woj < len(woj_names) else ""
            missing = []
            if not phone:
                missing.append("phone")
            if not website:
                missing.append("website")
            if hours is None:
                missing.append("hours")
            writer.writerow([
                rid, nips.get(str(rid), ""), name or "", street or "", postcode or "",
                city or "", woj_name, lat, lng, phone or "", website or "",
                known, *cells,
                src or "", "yes" if phone else "no", "yes" if website else "no",
                "yes" if hours else "no", ",".join(missing),
            ])

    total = len(data.get("s", []))
    print(f"Wrote {out_path} ({total} rows).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
