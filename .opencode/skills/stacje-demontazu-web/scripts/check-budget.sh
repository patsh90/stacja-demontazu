#!/usr/bin/env bash
# Prints the gzipped size of every shipped file and fails if a budget is exceeded.
# Usage: bash check-budget.sh [site-root]   (default: current directory)
set -euo pipefail
cd "${1:-.}"

fail=0

gz_size() {
  gzip -9 -c "$1" | wc -c
}

check() {
  local label=$1 limit=$2
  shift 2
  local total=0 size file
  for file in "$@"; do
    if [ ! -f "$file" ]; then
      echo "MISSING: $file"
      fail=1
      continue
    fi
    size=$(gz_size "$file")
    printf '  %-36s %7d B\n' "$file" "$size"
    total=$((total + size))
  done
  printf '%-38s %7d B  (limit %d B)\n' "$label" "$total" "$limit"
  if [ "$total" -gt "$limit" ]; then
    echo "FAIL: $label is over budget"
    fail=1
  fi
  echo
}

check "App shell: HTML + CSS + JS" 20480 index.html css/*.css js/*.js
check "Data: stations.json" 81920 data/stations.json
check "Leaflet (loaded only with the map)" 51200 vendor/leaflet/leaflet.js vendor/leaflet/leaflet.css

if [ "$fail" -eq 0 ]; then
  echo "OK: all budgets met"
fi
exit "$fail"
