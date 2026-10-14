// Pure helpers: no DOM, no network. Everything here is covered by tests/utils.test.js.
// If you add logic that can be pure (filtering, formatting, parsing), put it here and test it.

export const DAY_NAMES = ['Poniedziałek', 'Wtorek', 'Środa', 'Czwartek', 'Piątek', 'Sobota', 'Niedziela'];
export const STATION_FORMS = ['stacja', 'stacje', 'stacji']; // 1 stacja, 2 stacje, 5 stacji
export const STATION_FORMS_ACCUSATIVE = ['stację', 'stacje', 'stacji']; // "Pominięto 1 stację"

const collator = new Intl.Collator('pl');
const pluralRules = new Intl.PluralRules('pl');
const WEEKDAYS_EN = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const warsawFormat = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/Warsaw',
  weekday: 'short',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});

// ---------- Text ----------

// "Łódź  Kaliska" -> "lodz kaliska". Used for diacritic-insensitive search.
// "ł" is a separate letter (not "l" + accent), so NFD alone does not handle it.
export function normalize(text) {
  return String(text ?? '')
    .toLowerCase()
    .replace(/ł/g, 'l')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

export function digitsOnly(text) {
  return String(text ?? '').replace(/\D/g, '');
}

export function capitalize(text) {
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : '';
}

// pluralPl(5, STATION_FORMS) -> "stacji"
export function pluralPl(count, [one, few, many]) {
  const category = pluralRules.select(count);
  if (category === 'one') return one;
  if (category === 'few') return few;
  return many;
}

// "2026-09-18" -> "18.09.2026"
export function formatDatePl(isoDate) {
  const [year, month, day] = String(isoDate).split('-');
  return day && month && year ? `${day}.${month}.${year}` : String(isoDate ?? '');
}

export function formatAddress(street, postcode, city) {
  const place = [postcode, city].filter(Boolean).join(' ');
  return [street, place].filter(Boolean).join(', ');
}

// ---------- Phone ----------

function nationalDigits(phone) {
  let digits = digitsOnly(phone);
  if (digits.length === 11 && digits.startsWith('48')) digits = digits.slice(2);
  return digits;
}

export function formatPhone(phone) {
  const digits = nationalDigits(phone);
  if (digits.length !== 9) return String(phone ?? '');
  return `${digits.slice(0, 3)} ${digits.slice(3, 6)} ${digits.slice(6)}`;
}

export function phoneHref(phone) {
  const digits = nationalDigits(phone);
  return digits.length === 9 ? `tel:+48${digits}` : `tel:${digitsOnly(phone)}`;
}

// ---------- Geography ----------

const EARTH_DIAMETER_KM = 12742;

// Great-circle distance (haversine), in km.
export function distanceKm(lat1, lng1, lat2, lng2) {
  const toRad = (degrees) => (degrees * Math.PI) / 180;
  const a =
    Math.sin(toRad(lat2 - lat1) / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(toRad(lng2 - lng1) / 2) ** 2;
  return EARTH_DIAMETER_KM * Math.asin(Math.sqrt(a));
}

// 3.44 -> "3,4 km", 27.6 -> "28 km" (Polish decimal comma).
export function formatDistance(km) {
  const digits = km < 10 ? 1 : 0;
  return `${km.toLocaleString('pl-PL', { minimumFractionDigits: digits, maximumFractionDigits: digits })} km`;
}

export function navigationUrl(lat, lng) {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
}

// ---------- Opening hours ----------
// Data format (see references/data-contract.md):
//   hours = null (unknown) or 7 strings, Monday..Sunday.
//   ""                    closed that day
//   "0800-1600"           one range
//   "0800-1200,1300-1600" several ranges
//   "2200-0200"           range past midnight (end <= start)

// "0800-1600" -> [480, 960] minutes since midnight, or null if malformed.
export function parseRange(text) {
  const match = /^(\d{2})(\d{2})-(\d{2})(\d{2})$/.exec(text.trim());
  if (!match) return null;
  const [start, end] = [
    Number(match[1]) * 60 + Number(match[2]),
    Number(match[3]) * 60 + Number(match[4]),
  ];
  const valid = Number(match[2]) < 60 && Number(match[4]) < 60 && start <= 1440 && end <= 1440;
  return valid ? [start, end] : null;
}

export function parseDay(text) {
  if (!text) return [];
  return text.split(',').map(parseRange).filter(Boolean);
}

export function formatMinutes(minutes) {
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}`;
}

export function formatDay(text) {
  const ranges = parseDay(text);
  if (!ranges.length) return 'nieczynne';
  return ranges.map(([start, end]) => `${formatMinutes(start)}–${formatMinutes(end)}`).join(', ');
}

// Current weekday (0 = Monday) and minutes since midnight in Polish time,
// regardless of the visitor's own time zone.
export function warsawNow(date = new Date()) {
  const parts = {};
  for (const part of warsawFormat.formatToParts(date)) parts[part.type] = part.value;
  return {
    day: WEEKDAYS_EN.indexOf(parts.weekday),
    minutes: Number(parts.hour) * 60 + Number(parts.minute),
  };
}

// true / false, or null when hours are unknown.
export function isOpenAt(hours, day, minutes) {
  if (!Array.isArray(hours) || hours.length !== 7) return null;
  for (const [start, end] of parseDay(hours[day])) {
    const overnight = end <= start;
    if (overnight ? minutes >= start : minutes >= start && minutes < end) return true;
  }
  // A range that started yesterday and runs past midnight.
  for (const [start, end] of parseDay(hours[(day + 6) % 7])) {
    if (end <= start && minutes < end) return true;
  }
  return false;
}

// true / false, or null when hours are unknown.
export function isOpenOnDay(hours, day) {
  if (!Array.isArray(hours) || hours.length !== 7) return null;
  return parseDay(hours[day]).length > 0;
}

// ---------- Stations ----------

// Converts one compact row from stations.json into a readable object
// and precomputes the search fields once, so filtering stays cheap.
export function toStation(row) {
  const [id, lat, lng, woj, name, street, postcode, city, phone, hours, src, website = null] = row;
  return {
    id: String(id),
    lat,
    lng,
    woj,
    name,
    street,
    postcode,
    city,
    phone,
    hours,
    src,
    website,
    address: formatAddress(street, postcode, city),
    searchText: normalize([name, street, postcode, city].join(' ')),
    phoneDigits: digitsOnly(phone),
  };
}

// filters: { query, woj, openNow, day, center, radiusKm }
//   woj/day: -1 means "any"; center: null or { lat, lng }.
// now: result of warsawNow().
// Returns { items: [{ station, distance }], missingHours } where missingHours counts
// stations that matched everything else but were dropped because their hours are unknown.
export function filterStations(stations, filters, now) {
  const terms = normalize(filters.query).split(' ').filter(Boolean);
  const queryDigits = digitsOnly(filters.query);
  const usesHours = filters.openNow || filters.day >= 0;
  const items = [];
  let missingHours = 0;

  for (const station of stations) {
    if (filters.woj >= 0 && station.woj !== filters.woj) continue;

    if (terms.length) {
      const textMatch = terms.every((term) => station.searchText.includes(term));
      const phoneMatch = queryDigits.length >= 3 && station.phoneDigits.includes(queryDigits);
      if (!textMatch && !phoneMatch) continue;
    }

    let distance = null;
    if (filters.center) {
      distance = distanceKm(filters.center.lat, filters.center.lng, station.lat, station.lng);
      if (distance > filters.radiusKm) continue;
    }

    if (usesHours) {
      if (station.hours === null) {
        missingHours += 1;
        continue;
      }
      if (filters.openNow && !isOpenAt(station.hours, now.day, now.minutes)) continue;
      if (filters.day >= 0 && !isOpenOnDay(station.hours, filters.day)) continue;
    }

    items.push({ station, distance });
  }
  return { items, missingHours };
}

export function sortByName(items) {
  return [...items].sort((a, b) => collator.compare(a.station.name, b.station.name));
}

export function sortByDistance(items) {
  return [...items].sort((a, b) => a.distance - b.distance);
}

// Returns an array with one (name-sorted) list per voivodeship index.
export function groupByWoj(items, wojCount) {
  const groups = Array.from({ length: wojCount }, () => []);
  for (const item of items) groups[item.station.woj].push(item);
  return groups.map(sortByName);
}

export function debounce(fn, waitMs) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), waitMs);
  };
}
