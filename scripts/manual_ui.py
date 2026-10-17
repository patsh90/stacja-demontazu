#!/usr/bin/env python3
"""Dev-only: a tiny local UI to fill phone, website and opening hours by hand.

Serves a page on http://127.0.0.1:8770 and a small JSON API:
  GET  /api/items    -> the stations from data/stations.json with current values + status
  POST /api/contact  -> {"id","phone","website","hours"} saved to data/manual_contacts.json

Manual values win over scraped ones. build_data.py merges the file with --manual and marks
those rows src "manual". This tool is not part of the shipped site.

Hours: seven inputs, Monday..Sunday. Accepts "8-16", "8:00-16:00", "8-12,13-16", "24h",
"nieczynne"; an empty day means closed. Sending "hours": null clears the manual hours.

Usage:
  python3 scripts/manual_ui.py [--port 8770] [--open]
"""
import argparse
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import (  # noqa: E402
    normalize_day_hours, normalize_phone, normalize_website, pretty_day,
)

STATE = {"stations": "data/stations.json", "manual": "data/manual_contacts.json"}


def load_manual():
    path = Path(STATE["manual"])
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def load_items():
    data = json.loads(Path(STATE["stations"]).read_text(encoding="utf-8"))
    manual = load_manual()
    items = []
    for row in data.get("s", []):
        row = list(row) + [None] * 12
        (rid, _, _, _, name, street, postcode, city,
         phone, row_hours, src, website) = row[:12]
        override = manual.get(str(rid)) or {}
        phone = override.get("phone") or phone
        website = override.get("website") or website
        hours = override.get("hours") if isinstance(override.get("hours"), list) else row_hours
        if not (isinstance(hours, list) and len(hours) == 7):
            hours = None
        place = " ".join(p for p in [postcode, city] if p)
        address = ", ".join(p for p in [street, place] if p)
        items.append({
            "id": str(rid), "name": name or "", "address": address, "city": city or "",
            "phone": phone or "", "website": website or "",
            "hours": hours,
            "hoursText": [pretty_day(day) for day in hours] if hours else [""] * 7,
            "src": "manual" if override else (src or ""),
            "hasPhone": bool(phone), "hasWebsite": bool(website), "hasHours": bool(hours),
        })
    return items


def progress(items):
    return {
        "total": len(items),
        "withPhone": sum(1 for i in items if i["hasPhone"]),
        "withWebsite": sum(1 for i in items if i["hasWebsite"]),
        "withHours": sum(1 for i in items if i["hasHours"]),
        "complete": sum(1 for i in items if i["hasPhone"] and i["hasWebsite"]),
    }


def save_contact(payload):
    """Returns (ok, error). 'hours' absent leaves hours untouched, null clears them."""
    rid = str(payload.get("id") or "").strip()
    if not rid:
        return False, "brak id"
    phone = normalize_phone(payload.get("phone"))
    website = normalize_website(payload.get("website"))

    hours = "__absent__"
    if "hours" in payload:
        raw = payload["hours"]
        if raw is None:
            hours = None
        elif isinstance(raw, list) and len(raw) == 7:
            parsed = [normalize_day_hours(day) for day in raw]
            if any(day is None for day in parsed):
                return False, "nieprawidłowe godziny"
            hours = parsed
        else:
            return False, "nieprawidłowe godziny"

    path = Path(STATE["manual"])
    manual = load_manual()
    entry = manual.get(rid) or {}
    if "phone" in payload:
        if phone:
            entry["phone"] = phone
        else:
            entry.pop("phone", None)
    if "website" in payload:
        if website:
            entry["website"] = website
        else:
            entry.pop("website", None)
    if hours != "__absent__":
        if hours is None:
            entry.pop("hours", None)
        else:
            entry["hours"] = hours
    if entry:
        manual[rid] = entry
    else:
        manual.pop(rid, None)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manual, ensure_ascii=False, indent=0), encoding="utf-8")
    return True, ""


PAGE = """<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Uzupełnianie kontaktów</title>
<style>
  :root { --line:#d9d9d9; --muted:#666; --accent:#1d6b45; --bad:#8b3a2b; --bg:#fff; }
  * { box-sizing: border-box; }
  body { margin:0; font:16px/1.4 system-ui, sans-serif; color:#111; background:#f6f7f6; }
  header { position:sticky; top:0; z-index:2; background:var(--bg); border-bottom:1px solid var(--line);
           padding:.75rem 1rem; }
  h1 { font-size:1.1rem; margin:0 0 .4rem; }
  .bar { height:8px; background:#e6e9e6; border-radius:999px; overflow:hidden; }
  .bar > span { display:block; height:100%; background:var(--accent); width:0; }
  .controls { display:flex; gap:.5rem; flex-wrap:wrap; margin-top:.5rem; align-items:center; }
  select, input, button { font:inherit; }
  input, select { padding:.4rem .5rem; border:1px solid var(--line); border-radius:6px; }
  button { padding:.45rem .8rem; border:1px solid var(--accent); background:var(--accent);
           color:#fff; border-radius:6px; cursor:pointer; }
  main { max-width:920px; margin:0 auto; padding:1rem; display:grid; gap:.6rem; }
  .card { background:var(--bg); border:1px solid var(--line); border-radius:8px; padding:.7rem .8rem; }
  .card__head { display:flex; gap:.6rem; align-items:baseline; flex-wrap:wrap; }
  .id { font-family:ui-monospace, monospace; color:var(--muted); font-size:.85rem; }
  .name { font-weight:600; color:#111; text-decoration:none; border-bottom:1px dotted #b5b5b5; }
  .name:hover { border-bottom-color:var(--accent); }
  .addr { color:var(--muted); font-size:.9rem; margin:.15rem 0 .5rem; }
  .badges span { font-size:.8rem; padding:.05rem .45rem; border-radius:999px; margin-right:.3rem; }
  .ok { background:#e2f1e9; color:var(--accent); }
  .no { background:#f8e7e3; color:var(--bad); }
  .fields { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr) auto; gap:.4rem; }
  .fields input { width:100%; }
  .hours { margin-top:.4rem; }
  .hours summary { cursor:pointer; color:var(--muted); font-size:.9rem; }
  .hours-grid { display:grid; grid-template-columns:repeat(7, minmax(0,1fr)); gap:.35rem;
                margin:.5rem 0; }
  .hours-prefill { display:flex; gap:.4rem; align-items:center; margin:.4rem 0 0; }
  .hours-prefill input { width:8rem; }
  .hours-grid label { display:flex; flex-direction:column; gap:.15rem; font-size:.8rem; color:var(--muted); }
  .hours-grid input { width:100%; }
  .hours-clear { border-color:var(--line); background:#fff; color:#444; padding:.3rem .6rem; font-size:.85rem; }
  .saved { color:var(--accent); font-size:.85rem; margin-left:.4rem; }
  .err { color:var(--bad); font-size:.85rem; margin-left:.4rem; }
  .empty { color:var(--muted); padding:1rem; }
  @media (max-width:640px) { .fields { grid-template-columns:1fr; }
    .hours-grid { grid-template-columns:repeat(2, minmax(0,1fr)); } }
</style>
</head>
<body>
<header>
  <h1>Uzupełnianie kontaktów — <span id="prog"></span></h1>
  <div class="bar"><span id="bar"></span></div>
  <div class="controls">
    <label>Pokaż:
      <select id="filter">
        <option value="phone">Bez telefonu</option>
        <option value="either">Bez telefonu lub www</option>
        <option value="website">Bez www</option>
        <option value="hours">Bez godzin</option>
        <option value="withHours">Z godzinami</option>
        <option value="all">Wszystkie</option>
        <option value="done">Zrobione (telefon i www)</option>
      </select>
    </label>
    <label>Szukaj: <input id="q" type="search" placeholder="nazwa lub miasto" autocomplete="off"></label>
    <span id="count" class="id"></span>
  </div>
</header>
<main id="list"></main>
<p class="empty" id="hint">Dane z <code>data/stations.json</code>. Zapis trafia do
<code>data/manual_contacts.json</code>. Puste pole kontaktu usuwa wpis ręczny. Godziny:
pn–nd, np. <code>8-16</code>, <code>8:00-16:00</code>, <code>8-12,13-16</code>, <code>24h</code>,
<code>nieczynne</code>; puste = zamknięte.</p>

<script>
const DAYS = ['Pn', 'Wt', 'Śr', 'Cz', 'Pt', 'So', 'Nd'];
const state = { items: [], filter: 'phone', q: '' };
const els = {
  filter: document.getElementById('filter'),
  q: document.getElementById('q'),
  list: document.getElementById('list'),
  prog: document.getElementById('prog'),
  bar: document.getElementById('bar'),
  count: document.getElementById('count'),
};

async function load() {
  const data = await (await fetch('/api/items')).json();
  state.items = data.items;
  render();
}

function visible(item) {
  const q = state.q.trim().toLowerCase();
  if (q && !(item.name.toLowerCase().includes(q) || item.city.toLowerCase().includes(q))) return false;
  if (state.filter === 'phone') return !item.hasPhone;
  if (state.filter === 'website') return !item.hasWebsite;
  if (state.filter === 'either') return !item.hasPhone || !item.hasWebsite;
  if (state.filter === 'hours') return !item.hasHours;
  if (state.filter === 'withHours') return item.hasHours;
  if (state.filter === 'done') return item.hasPhone && item.hasWebsite;
  return true;
}

function render() {
  const total = state.items.length;
  const withPhone = state.items.filter(i => i.hasPhone).length;
  const withWebsite = state.items.filter(i => i.hasWebsite).length;
  const withHours = state.items.filter(i => i.hasHours).length;
  const complete = state.items.filter(i => i.hasPhone && i.hasWebsite).length;
  els.prog.textContent =
    `zrobione ${complete}/${total} · telefon ${withPhone} · www ${withWebsite} · godziny ${withHours}`;
  els.bar.style.width = total ? (complete / total * 100) + '%' : '0';

  const items = state.items.filter(visible);
  els.count.textContent = `widoczne: ${items.length}`;
  els.list.replaceChildren(...items.map(card));
}

function card(item) {
  const el = document.createElement('article');
  el.className = 'card';

  const head = document.createElement('div');
  head.className = 'card__head';
  const id = document.createElement('span');
  id.className = 'id';
  id.textContent = item.id;
  const name = document.createElement('a');
  name.className = 'name';
  name.target = '_blank';
  name.rel = 'noopener';
  name.title = 'Szukaj w Google';
  name.href = 'https://www.google.com/search?q=' +
              encodeURIComponent(`${item.name} ${item.city}`.trim());
  name.textContent = item.name;
  const badges = document.createElement('span');
  badges.className = 'badges';
  badges.append(badge(item.hasPhone, 'telefon'), badge(item.hasWebsite, 'www'),
                badge(item.hasHours, 'godziny'));
  head.append(id, name, badges);

  const addr = document.createElement('div');
  addr.className = 'addr';
  addr.textContent = item.address || '(brak adresu)';

  const fields = document.createElement('div');
  fields.className = 'fields';
  const phone = document.createElement('input');
  phone.type = 'tel';
  phone.placeholder = 'telefon';
  phone.value = item.phone;
  const site = document.createElement('input');
  site.type = 'url';
  site.placeholder = 'https://…';
  site.value = item.website;
  const save = document.createElement('button');
  save.type = 'button';
  save.textContent = 'Zapisz';
  fields.append(phone, site, save);

  let hoursTouched = false;
  let hoursCleared = false;
  const details = document.createElement('details');
  details.className = 'hours';
  const summary = document.createElement('summary');
  summary.textContent = item.hasHours ? 'Godziny otwarcia — edytuj' : 'Godziny otwarcia — dodaj';
  const grid = document.createElement('div');
  grid.className = 'hours-grid';
  const hoursInputs = DAYS.map((label, index) => {
    const lab = document.createElement('label');
    const span = document.createElement('span');
    span.textContent = label;
    const input = document.createElement('input');
    input.type = 'text';
    input.placeholder = '8-16';
    input.value = item.hoursText[index] || '';
    input.addEventListener('input', () => { hoursTouched = true; hoursCleared = false; });
    lab.append(span, input);
    grid.append(lab);
    return input;
  });
  const prefillRow = document.createElement('div');
  prefillRow.className = 'hours-prefill';
  const prefillValue = document.createElement('input');
  prefillValue.type = 'text';
  prefillValue.placeholder = 'np. 8-16';
  const prefillBtn = document.createElement('button');
  prefillBtn.type = 'button';
  prefillBtn.className = 'hours-clear';
  prefillBtn.textContent = 'Uzupełnij pn–pt';
  const prefillWeekdays = () => {
    const value = prefillValue.value.trim();
    if (!value) return;
    hoursInputs.slice(0, 5).forEach(input => { input.value = value; });
    hoursTouched = true;
    hoursCleared = false;
    hoursInputs[5].focus();
  };
  prefillBtn.addEventListener('click', prefillWeekdays);
  prefillValue.addEventListener('keydown', e => {
    if (e.key === 'Enter') { e.preventDefault(); prefillWeekdays(); }
  });
  prefillRow.append(prefillValue, prefillBtn);

  const clearHours = document.createElement('button');
  clearHours.type = 'button';
  clearHours.className = 'hours-clear';
  clearHours.textContent = 'Wyczyść godziny';
  clearHours.addEventListener('click', () => {
    hoursInputs.forEach(i => { i.value = ''; });
    hoursTouched = true;
    hoursCleared = true;
  });
  details.append(summary, prefillRow, grid, clearHours);

  const saved = document.createElement('span');
  saved.className = 'saved';

  const commit = async () => {
    saved.className = 'saved';
    saved.textContent = '';
    const body = { id: item.id, phone: phone.value, website: site.value };
    if (hoursTouched) body.hours = hoursCleared ? null : hoursInputs.map(i => i.value);
    let res;
    try {
      res = await fetch('/api/contact', { method: 'POST', body: JSON.stringify(body) });
    } catch (error) {
      saved.className = 'err'; saved.textContent = 'błąd sieci'; return;
    }
    if (!res.ok) { saved.className = 'err'; saved.textContent = 'błąd zapisu'; return; }
    item.phone = phone.value.trim();
    item.website = site.value.trim();
    item.hasPhone = !!item.phone;
    item.hasWebsite = !!item.website;
    if (hoursTouched) {
      if (hoursCleared) { item.hours = null; item.hasHours = false; item.hoursText = ['', '', '', '', '', '', '']; }
      else {
        item.hoursText = hoursInputs.map(i => i.value.trim());
        item.hasHours = item.hoursText.some(v => v !== '');
      }
    }
    render();
    const first = els.list.querySelector('input[type=tel]');
    if (first) first.focus();
  };

  save.addEventListener('click', commit);
  for (const input of [phone, site]) {
    input.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); commit(); } });
  }
  el.append(head, addr, fields, details, saved);
  return el;
}

function badge(ok, label) {
  const s = document.createElement('span');
  s.className = ok ? 'ok' : 'no';
  s.textContent = `${label} ${ok ? '✓' : '—'}`;
  return s;
}

els.filter.addEventListener('change', () => { state.filter = els.filter.value; render(); });
els.q.addEventListener('input', () => { state.q = els.q.value; render(); });
load();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/items":
            items = load_items()
            self._send(200, json.dumps({"items": items, **progress(items)}, ensure_ascii=False),
                       "application/json; charset=utf-8")
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def do_POST(self):
        if self.path != "/api/contact":
            self._send(404, "not found", "text/plain; charset=utf-8")
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            payload = None
        ok, error = save_contact(payload) if payload else (False, "bad json")
        self._send(200 if ok else 400, json.dumps({"ok": ok, "error": error}),
                   "application/json; charset=utf-8")

    def log_message(self, *args):  # keep the console quiet
        pass


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local UI to fill contacts by hand")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--stations", default="data/stations.json")
    parser.add_argument("--manual", default="data/manual_contacts.json")
    parser.add_argument("--open", action="store_true", help="open the page in a browser")
    args = parser.parse_args(argv)

    STATE["stations"] = args.stations
    STATE["manual"] = args.manual
    if not Path(args.stations).exists():
        print(f"{args.stations} not found — run scripts/build_data.py first.", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Serving {len(load_items())} stations at {url} (Ctrl-C to stop).")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
