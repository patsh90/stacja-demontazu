// Entry point. Data flow is one-directional:
//   user event -> change `state` -> render() -> DOM (+ map if it is loaded)
// Never change the DOM from event handlers directly; change state and call render().
import {
  STATION_FORMS, STATION_FORMS_ACCUSATIVE, capitalize, debounce, filterStations, formatDatePl, groupByWoj,
  pluralPl, sortByDistance, toStation, warsawNow,
} from './utils.js';
import { createStationItem } from './render.js';
import { ensureMap, focusStation, isMapReady, refreshMapSize, updateMap } from './map.js';

const DATA_URL = 'data/stations.json';
const NOMINATIM_URL = 'https://nominatim.openstreetmap.org/search';
const RADII = [10, 25, 50, 100];
const AUTO_OPEN_LIMIT = 60; // open all voivodeship groups when a search has this many results or fewer
const DESKTOP = window.matchMedia('(min-width: 900px)');

const state = {
  loaded: false,
  stations: [],
  wojNames: [],
  updated: '',
  query: '',
  woj: -1, // -1 = all
  openNow: false,
  day: -1, // -1 = any day, 0 = Monday
  center: null, // null or { lat, lng, label }
  radiusKm: 25,
  view: 'list', // phones only: 'list' | 'map'
  openGroups: new Set(), // voivodeship groups the user opened while browsing
  lastItems: [],
};

const els = {
  app: document.querySelector('.app'),
  searchForm: document.getElementById('search-form'),
  query: document.getElementById('query'),
  locate: document.getElementById('btn-locate'),
  filtersToggle: document.getElementById('btn-filters'),
  filtersPanel: document.getElementById('filters-panel'),
  filtersCount: document.getElementById('filters-count'),
  woj: document.getElementById('filter-woj'),
  day: document.getElementById('filter-day'),
  openNow: document.getElementById('filter-open'),
  radius: document.getElementById('filter-radius'),
  placeForm: document.getElementById('place-form'),
  placeInput: document.getElementById('place-input'),
  locationBar: document.getElementById('location-bar'),
  locationText: document.getElementById('location-text'),
  clearLocation: document.getElementById('btn-clear-location'),
  viewButtons: document.querySelectorAll('[data-view-target]'),
  status: document.getElementById('status'),
  list: document.getElementById('results-list'),
  updated: document.getElementById('data-updated'),
  map: document.getElementById('map'),
};

init();

async function init() {
  bindEvents();
  setFiltersOpen(DESKTOP.matches);
  setStatus('Wczytywanie danych…');

  try {
    const response = await fetch(DATA_URL, { cache: 'no-cache' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    state.wojNames = data.woj;
    state.stations = data.s.map(toStation);
    state.updated = data.updated;
  } catch (error) {
    console.error(error);
    setStatus('Nie udało się wczytać listy stacji. Sprawdź połączenie i odśwież stronę.');
    return;
  }

  state.loaded = true;
  fillWojSelect();
  els.updated.textContent = formatDatePl(state.updated);
  els.updated.dateTime = state.updated;
  readUrl();
  syncControls();
  render();
  observeMap();
}

// ---------- Events ----------

function bindEvents() {
  const renderSoon = debounce(render, 150);

  els.query.addEventListener('input', () => {
    state.query = els.query.value;
    renderSoon();
  });
  els.searchForm.addEventListener('submit', (event) => {
    event.preventDefault();
    els.query.blur(); // closes the phone keyboard so results are visible
  });
  els.woj.addEventListener('change', () => {
    state.woj = Number(els.woj.value);
    render();
  });
  els.day.addEventListener('change', () => {
    state.day = Number(els.day.value);
    render();
  });
  els.openNow.addEventListener('change', () => {
    state.openNow = els.openNow.checked;
    render();
  });
  els.radius.addEventListener('change', () => {
    state.radiusKm = Number(els.radius.value);
    render();
  });
  els.filtersToggle.addEventListener('click', () => setFiltersOpen(els.filtersPanel.hidden));
  els.locate.addEventListener('click', locateUser);
  els.placeForm.addEventListener('submit', onPlaceSubmit);
  els.clearLocation.addEventListener('click', () => setCenter(null));
  els.viewButtons.forEach((button) => {
    button.addEventListener('click', () => setView(button.dataset.viewTarget));
  });
  els.list.addEventListener('click', onListClick); // one delegated listener for all stations
  DESKTOP.addEventListener('change', refreshMapSize);
}

function onListClick(event) {
  const button = event.target.closest('[data-action="show-on-map"]');
  if (!button) return;
  if (!DESKTOP.matches) setView('map');
  loadMap().then(() => focusStation(button.dataset.id));
}

function onMapClick(lat, lng) {
  setCenter({ lat, lng, label: 'Punkt na mapie' });
}

function locateUser() {
  if (!('geolocation' in navigator)) {
    setStatus('Ta przeglądarka nie udostępnia lokalizacji. Wpisz miejscowość w filtrach.');
    return;
  }
  els.locate.disabled = true;
  setStatus('Ustalanie lokalizacji…');
  navigator.geolocation.getCurrentPosition(
    (position) => {
      els.locate.disabled = false;
      setCenter({
        lat: position.coords.latitude,
        lng: position.coords.longitude,
        label: 'Twoja lokalizacja',
      });
    },
    () => {
      els.locate.disabled = false;
      setStatus('Brak dostępu do lokalizacji. Wpisz miejscowość w filtrach albo kliknij na mapie.');
    },
    { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
  );
}

// Nominatim usage policy: search on submit only (no autocomplete), max 1 request per second.
async function onPlaceSubmit(event) {
  event.preventDefault();
  const text = els.placeInput.value.trim();
  if (!text) return;
  setStatus('Szukanie miejscowości…');
  const params = new URLSearchParams({
    q: text,
    format: 'jsonv2',
    countrycodes: 'pl',
    limit: '1',
    'accept-language': 'pl',
  });
  try {
    const response = await fetch(`${NOMINATIM_URL}?${params}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const [place] = await response.json();
    if (!place) {
      setStatus(`Nie znaleziono miejscowości „${text}”.`);
      return;
    }
    setCenter({ lat: Number(place.lat), lng: Number(place.lon), label: text });
  } catch (error) {
    console.error(error);
    setStatus('Wyszukiwanie miejscowości nie działa. Spróbuj ponownie później.');
  }
}

// ---------- State changes ----------

function setCenter(center) {
  state.center = center;
  syncControls();
  render();
}

function setView(view) {
  state.view = view;
  els.app.dataset.view = view;
  els.viewButtons.forEach((button) => {
    button.setAttribute('aria-pressed', String(button.dataset.viewTarget === view));
  });
  if (view === 'map') loadMap();
}

function setFiltersOpen(open) {
  els.filtersPanel.hidden = !open;
  els.filtersToggle.setAttribute('aria-expanded', String(open));
}

// ---------- Rendering ----------

function render() {
  if (!state.loaded) return;
  const now = warsawNow();
  const { items, missingHours } = filterStations(state.stations, {
    query: state.query,
    woj: state.woj,
    openNow: state.openNow,
    day: state.day,
    center: state.center,
    radiusKm: state.radiusKm,
  }, now);
  state.lastItems = items;

  els.list.replaceChildren(state.center ? renderNearest(items, now) : renderGroups(items, now));
  setStatus(statusText(items.length, missingHours));
  updateFiltersCount();
  writeUrl();
  if (isMapReady()) updateMap(items, state.center, state.radiusKm);
}

// With a location: one flat list sorted by distance (groups would only repeat it).
function renderNearest(items, now) {
  if (!items.length) return emptyMessage();
  const section = document.createElement('section');
  const title = document.createElement('h2');
  title.className = 'section-title';
  title.textContent = 'Najbliższe stacje';
  const list = document.createElement('ol');
  list.className = 'station-list';
  for (const item of sortByDistance(items)) list.append(createStationItem(item, now));
  section.append(title, list);
  return section;
}

// Without a location: collapsible groups per voivodeship.
function renderGroups(items, now) {
  if (!items.length) return emptyMessage();
  const groups = groupByWoj(items, state.wojNames.length);
  const nonEmpty = groups.filter((group) => group.length).length;
  const autoOpen = nonEmpty === 1 || (hasActiveSearch() && items.length <= AUTO_OPEN_LIMIT);
  const fragment = document.createDocumentFragment();
  groups.forEach((groupItems, wojIndex) => {
    if (!groupItems.length) return;
    const open = autoOpen || state.openGroups.has(wojIndex);
    fragment.append(createGroup(wojIndex, groupItems, now, open));
  });
  return fragment;
}

// Station items are built only when a group is first opened: keeps the DOM small.
function createGroup(wojIndex, items, now, open) {
  const details = document.createElement('details');
  details.className = 'group';
  const summary = document.createElement('summary');
  summary.className = 'group__summary';
  const title = document.createElement('h2');
  title.className = 'group__title';
  title.textContent = capitalize(state.wojNames[wojIndex]);
  const count = document.createElement('span');
  count.className = 'group__count';
  count.textContent = String(items.length);
  summary.append(title, count);
  const list = document.createElement('ol');
  list.className = 'station-list';
  details.append(summary, list);

  let filled = false;
  const fill = () => {
    if (filled) return;
    filled = true;
    for (const item of items) list.append(createStationItem(item, now));
  };

  details.addEventListener('toggle', () => {
    if (details.open) fill();
    if (hasActiveSearch()) return; // remember only choices made while browsing the full list
    if (details.open) state.openGroups.add(wojIndex);
    else state.openGroups.delete(wojIndex);
  });

  if (open) {
    fill();
    details.open = true;
  }
  return details;
}

function emptyMessage() {
  const message = document.createElement('p');
  message.className = 'empty';
  message.textContent = state.center
    ? 'Brak stacji w tym promieniu. Zwiększ promień albo zmień filtry.'
    : 'Brak stacji dla tych kryteriów. Zmień wyszukiwanie albo filtry.';
  return message;
}

function statusText(count, missingHours) {
  let text = `${count} ${pluralPl(count, STATION_FORMS)}`;
  if (state.center) text += ` w promieniu ${state.radiusKm} km`;
  if (missingHours > 0) {
    text += `. Pominięto ${missingHours} ${pluralPl(missingHours, STATION_FORMS_ACCUSATIVE)} bez godzin otwarcia`;
  }
  return text;
}

function setStatus(text) {
  els.status.textContent = text;
}

function hasActiveSearch() {
  return state.query.trim() !== '' || state.woj >= 0 || state.openNow || state.day >= 0;
}

function updateFiltersCount() {
  const count = Number(state.woj >= 0) + Number(state.openNow) + Number(state.day >= 0);
  els.filtersCount.hidden = count === 0;
  els.filtersCount.textContent = String(count);
}

// Copies state into the form controls (after reading the URL or setting a location).
function syncControls() {
  els.query.value = state.query;
  els.woj.value = String(state.woj);
  els.day.value = String(state.day);
  els.openNow.checked = state.openNow;
  els.radius.value = String(state.radiusKm);
  els.radius.disabled = state.center === null;
  els.locationBar.hidden = state.center === null;
  els.locationText.textContent = state.center ? state.center.label : '';
}

function fillWojSelect() {
  state.wojNames.forEach((name, index) => {
    els.woj.append(new Option(capitalize(name), String(index)));
  });
}

// ---------- Map ----------

// Load the map the first time its container becomes visible
// (immediately on desktop, after tapping "Mapa" on phones).
function observeMap() {
  const observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) {
      observer.disconnect();
      loadMap();
    }
  });
  observer.observe(els.map);
}

function loadMap() {
  return ensureMap(els.map, onMapClick)
    .then(() => {
      refreshMapSize();
      updateMap(state.lastItems, state.center, state.radiusKm);
    })
    .catch((error) => {
      console.error(error);
      setStatus('Nie udało się wczytać mapy. Lista działa normalnie.');
    });
}

// ---------- URL state (shareable links) ----------

function readUrl() {
  const params = new URLSearchParams(window.location.search);
  state.query = params.get('q') ?? '';
  state.woj = state.wojNames.indexOf(params.get('woj')); // -1 when missing or unknown
  state.openNow = params.get('open') === '1';
  const day = Number(params.get('day'));
  state.day = params.has('day') && Number.isInteger(day) && day >= 0 && day <= 6 ? day : -1;
  const radius = Number(params.get('r'));
  if (RADII.includes(radius)) state.radiusKm = radius;
  const lat = Number(params.get('lat'));
  const lng = Number(params.get('lng'));
  if (params.has('lat') && params.has('lng') && Number.isFinite(lat) && Number.isFinite(lng)) {
    state.center = { lat, lng, label: 'Punkt z linku' };
  }
}

function writeUrl() {
  const params = new URLSearchParams();
  if (state.query.trim()) params.set('q', state.query.trim());
  if (state.woj >= 0) params.set('woj', state.wojNames[state.woj]);
  if (state.openNow) params.set('open', '1');
  if (state.day >= 0) params.set('day', String(state.day));
  if (state.center) {
    // 2 decimals (~1 km): enough to share an area without exposing someone's exact home.
    params.set('lat', state.center.lat.toFixed(2));
    params.set('lng', state.center.lng.toFixed(2));
    params.set('r', String(state.radiusKm));
  }
  const search = params.toString();
  window.history.replaceState(null, '', search ? `?${search}` : window.location.pathname);
}
