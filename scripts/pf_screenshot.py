#!/usr/bin/env python3
"""Dev-only: render a Panorama Firm diagnostic page to a PNG.

Not part of the pipeline and never imported by it. It drives a headless
Chrome/Chromium already installed on the machine, so it needs no Python package.

Usage:
  python3 scripts/pf_screenshot.py --url "https://panoramafirm.pl/szukaj?what=...&where=..."
  python3 scripts/pf_screenshot.py --html data/pf_diagnostics/<id>/search.html --out case.png

Both `--url` (a live page, e.g. one from data/pf_review.md) and `--html` (a saved
snapshot) render in the same headless browser.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

BROWSERS = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
            "chrome", "brave-browser")


def find_browser():
    for name in BROWSERS:
        path = shutil.which(name)
        if path:
            return path
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Screenshot a Panorama Firm diagnostic page")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url", help="a live URL, e.g. one from data/pf_review.md")
    source.add_argument("--html", help="a saved diagnostic HTML file to open instead")
    parser.add_argument("--out", default="screen.png")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=1600)
    args = parser.parse_args(argv)

    browser = find_browser()
    if not browser:
        print("No Chrome/Chromium on PATH (tried: %s)." % ", ".join(BROWSERS), file=sys.stderr)
        return 1

    target = args.url or Path(args.html).resolve().as_uri()
    out = Path(args.out).resolve()
    command = [browser, "--headless=new", "--disable-gpu", "--no-sandbox",
               f"--window-size={args.width},{args.height}",
               f"--screenshot={out}", target]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0 or not out.exists():
        print(result.stderr.strip() or "screenshot failed", file=sys.stderr)
        return 1
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
