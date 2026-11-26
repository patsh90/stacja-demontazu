// Builds DOM for one station from the <template id="station-template"> in index.html.
// Rule: data goes in with textContent / attributes only, never innerHTML.
import {
  DAY_NAMES, formatDay, formatDistance, formatPhone, isOpenAt, navigationUrl, phoneHref,
} from './utils.js';

const template = document.getElementById('station-template');

// item: { station, distance }, now: { day, minutes } from warsawNow()
export function createStationItem({ station, distance }, now) {
  const node = template.content.firstElementChild.cloneNode(true);

  node.querySelector('.station__name').textContent = station.name;
  node.querySelector('.station__address').textContent = station.address;

  const distanceEl = node.querySelector('.station__distance');
  if (distance === null) {
    distanceEl.remove();
  } else {
    distanceEl.textContent = formatDistance(distance);
  }

  const badge = node.querySelector('.badge');
  renderBadge(badge, isOpenAt(station.hours, now.day, now.minutes));
  if (distance === null && badge.hidden) node.querySelector('.station__meta').remove();

  const phone = node.querySelector('.station__phone');
  if (station.phone) {
    phone.href = phoneHref(station.phone);
    phone.textContent = formatPhone(station.phone);
    phone.setAttribute('aria-label', `Zadzwoń: ${formatPhone(station.phone)}`);
  } else {
    phone.remove();
  }

  const site = node.querySelector('.station__site');
  if (station.website) {
    site.href = station.website;
    site.setAttribute('aria-label', `Strona internetowa: ${station.name}`);
  } else {
    site.remove();
  }

  node.querySelector('.station__nav').href = navigationUrl(station.lat, station.lng);
  node.querySelector('[data-action="show-on-map"]').dataset.id = station.id;

  renderHours(node.querySelector('.station__hours'), station.hours, now.day);
  return node;
}

function renderBadge(badge, open) {
  if (open === null) return; // unknown hours: keep the badge hidden
  badge.hidden = false;
  badge.textContent = open ? 'Otwarte teraz' : 'Zamknięte';
  badge.classList.add(open ? 'badge--open' : 'badge--closed');
}

function renderHours(details, hours, today) {
  if (!hours) {
    const missing = document.createElement('p');
    missing.className = 'station__hours-missing';
    missing.textContent = 'Godziny otwarcia: brak danych';
    details.replaceWith(missing);
    return;
  }

  details.querySelector('summary').textContent = `Dziś: ${formatDay(hours[today])}`;
  const body = details.querySelector('tbody');
  hours.forEach((dayText, index) => {
    const row = body.insertRow();
    const dayCell = document.createElement('th');
    dayCell.scope = 'row';
    dayCell.textContent = index === today ? `${DAY_NAMES[index]} (dziś)` : DAY_NAMES[index];
    const timeCell = document.createElement('td');
    timeCell.textContent = formatDay(dayText);
    row.append(dayCell, timeCell);
    if (index === today) row.classList.add('is-today');
  });
}
