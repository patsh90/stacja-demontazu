// Map module. Nothing here downloads anything until ensureMap() is called,
// so visitors who never open the map never pay for Leaflet or tiles.
// Leaflet 1.9 is a classic (non-module) script: it is injected with a <script> tag
// and then available as window.L.
import { navigationUrl } from './utils.js';

const LEAFLET_CSS = 'vendor/leaflet/leaflet.css';
const LEAFLET_JS = 'vendor/leaflet/leaflet.js';

// Swap the tile provider here only. Keep the attribution: it is required.
export const TILES = {
  url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
};

const POLAND_BOUNDS = [[49.0, 14.1], [54.9, 24.2]];

let mapPromise = null;
let map = null;
let markerLayer = null;
let radiusCircle = null;
let lastFitKey = '';
const markersById = new Map();

export function isMapReady() {
  return map !== null;
}

// Loads Leaflet once and creates the map. Safe to call many times.
export function ensureMap(container, onMapClick) {
  if (!mapPromise) {
    mapPromise = Promise.all([loadStylesheet(LEAFLET_CSS), loadScript(LEAFLET_JS)])
      .then(() => createMap(container, onMapClick));
    mapPromise.catch(() => {
      mapPromise = null; // allow a retry after a network error
    });
  }
  return mapPromise;
}

// Call after the map container changes size or becomes visible
// (switching Lista -> Mapa on phones, rotating, resizing). Without it Leaflet shows grey tiles.
export function refreshMapSize() {
  if (map) map.invalidateSize();
}

// items: [{ station, distance }] (already filtered), center: null or { lat, lng }
export function updateMap(items, center, radiusKm) {
  if (!map) return;
  const L = window.L;
  const accent = cssVar('--accent');
  const focus = cssVar('--focus');

  markerLayer.clearLayers();
  markersById.clear();
  if (radiusCircle) {
    radiusCircle.remove();
    radiusCircle = null;
  }

  for (const { station } of items) {
    const marker = L.circleMarker([station.lat, station.lng], {
      radius: 7,
      weight: 2,
      color: '#ffffff',
      fillColor: accent,
      fillOpacity: 1,
    });
    marker.bindPopup(() => createPopup(station));
    marker.addTo(markerLayer);
    markersById.set(station.id, marker);
  }

  if (center) {
    radiusCircle = L.circle([center.lat, center.lng], {
      radius: radiusKm * 1000,
      color: focus,
      weight: 2,
      fill: false,
      interactive: false,
    }).addTo(map);
    L.circleMarker([center.lat, center.lng], {
      radius: 6,
      color: '#ffffff',
      weight: 2,
      fillColor: focus,
      fillOpacity: 1,
      interactive: false,
    }).addTo(markerLayer);
  }

  // Re-fit only when the location or radius changed, not on every keystroke.
  const fitKey = center ? `${center.lat},${center.lng},${radiusKm}` : '';
  if (fitKey && fitKey !== lastFitKey) map.fitBounds(radiusCircle.getBounds());
  lastFitKey = fitKey;
}

export function focusStation(id) {
  const marker = markersById.get(id);
  if (!marker) return;
  map.setView(marker.getLatLng(), Math.max(map.getZoom(), 14));
  marker.openPopup();
}

function createMap(container, onMapClick) {
  const L = window.L;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  map = L.map(container, {
    preferCanvas: true, // one canvas instead of ~1000 SVG nodes
    minZoom: 5,
    maxBounds: L.latLngBounds(POLAND_BOUNDS).pad(0.3),
    zoomAnimation: !reduceMotion,
    fadeAnimation: !reduceMotion,
    markerZoomAnimation: !reduceMotion,
  });
  map.fitBounds(POLAND_BOUNDS);
  L.tileLayer(TILES.url, { maxZoom: 19, attribution: TILES.attribution }).addTo(map);
  markerLayer = L.layerGroup().addTo(map);
  map.on('click', (event) => onMapClick(event.latlng.lat, event.latlng.lng));
  return map;
}

function createPopup(station) {
  const box = document.createElement('div');
  box.className = 'popup';
  const name = document.createElement('strong');
  name.textContent = station.name;
  const address = document.createElement('span');
  address.textContent = station.address;
  const link = document.createElement('a');
  link.href = navigationUrl(station.lat, station.lng);
  link.target = '_blank';
  link.rel = 'noopener';
  link.textContent = 'Nawiguj';
  box.append(name, address, link);
  return box;
}

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = src;
    script.onload = resolve;
    script.onerror = () => reject(new Error(`Nie udało się wczytać ${src}`));
    document.head.append(script);
  });
}

function loadStylesheet(href) {
  return new Promise((resolve, reject) => {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = href;
    link.onload = resolve;
    link.onerror = () => reject(new Error(`Nie udało się wczytać ${href}`));
    document.head.append(link);
  });
}
