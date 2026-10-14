// Run: node --test tests/
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  normalize, pluralPl, STATION_FORMS, formatPhone, phoneHref, distanceKm, formatDistance,
  parseRange, formatDay, warsawNow, isOpenAt, isOpenOnDay, toStation, filterStations, groupByWoj,
  capitalize, formatDatePl,
} from '../js/utils.js';

const WEEKDAYS = ['0800-1600', '0800-1600', '0800-1600', '0800-1600', '0800-1600', '0800-1300', ''];

test('normalize strips Polish diacritics, including ł', () => {
  assert.equal(normalize('  Łódź   ŻÓŁĆ Gęślą '), 'lodz zolc gesla');
  assert.equal(normalize(null), '');
});

test('capitalize keeps Polish letters', () => {
  assert.equal(capitalize('śląskie'), 'Śląskie');
  assert.equal(capitalize('łódzkie'), 'Łódzkie');
});

test('formatDatePl', () => {
  assert.equal(formatDatePl('2026-09-18'), '18.09.2026');
});

test('pluralPl picks the right Polish form', () => {
  assert.equal(pluralPl(1, STATION_FORMS), 'stacja');
  assert.equal(pluralPl(3, STATION_FORMS), 'stacje');
  assert.equal(pluralPl(5, STATION_FORMS), 'stacji');
  assert.equal(pluralPl(12, STATION_FORMS), 'stacji');
  assert.equal(pluralPl(22, STATION_FORMS), 'stacje');
  assert.equal(pluralPl(0, STATION_FORMS), 'stacji');
});

test('phone formatting and tel: links', () => {
  assert.equal(formatPhone('+48 600-123-456'), '600 123 456');
  assert.equal(phoneHref('600123456'), 'tel:+48600123456');
  assert.equal(formatPhone('12345'), '12345');
});

test('distanceKm Warszawa–Kraków is about 252 km', () => {
  const km = distanceKm(52.2297, 21.0122, 50.0647, 19.945);
  assert.ok(km > 250 && km < 254, String(km));
});

test('formatDistance uses a decimal comma', () => {
  assert.equal(formatDistance(3.44), '3,4 km');
  assert.equal(formatDistance(27.6), '28 km');
});

test('parseRange validates input', () => {
  assert.deepEqual(parseRange('0800-1600'), [480, 960]);
  assert.deepEqual(parseRange('0000-2400'), [0, 1440]);
  assert.equal(parseRange('0860-1600'), null);
  assert.equal(parseRange('8-16'), null);
});

test('formatDay', () => {
  assert.equal(formatDay('0800-1200,1300-1600'), '8:00–12:00, 13:00–16:00');
  assert.equal(formatDay(''), 'nieczynne');
});

test('warsawNow uses Polish time in winter and summer', () => {
  // Monday 5 Jan 2026, 11:30 UTC = 12:30 CET
  assert.deepEqual(warsawNow(new Date('2026-01-05T11:30:00Z')), { day: 0, minutes: 750 });
  // Sunday 5 Jul 2026, 22:30 UTC = Monday 00:30 CEST
  assert.deepEqual(warsawNow(new Date('2026-07-05T22:30:00Z')), { day: 0, minutes: 30 });
});

test('isOpenAt: normal day, boundaries, closed day, unknown', () => {
  assert.equal(isOpenAt(WEEKDAYS, 0, 480), true); // opens at 8:00
  assert.equal(isOpenAt(WEEKDAYS, 0, 960), false); // closed at 16:00 exactly
  assert.equal(isOpenAt(WEEKDAYS, 5, 790), false); // Saturday 13:10
  assert.equal(isOpenAt(WEEKDAYS, 6, 600), false); // Sunday closed
  assert.equal(isOpenAt(null, 0, 600), null);
});

test('isOpenAt: range past midnight continues into the next day', () => {
  const night = ['2200-0200', '', '', '', '', '', ''];
  assert.equal(isOpenAt(night, 0, 23 * 60), true); // Monday 23:00
  assert.equal(isOpenAt(night, 1, 60), true); // Tuesday 1:00
  assert.equal(isOpenAt(night, 1, 180), false); // Tuesday 3:00
  assert.equal(isOpenAt(night, 0, 60), false); // Monday 1:00 (Sunday was closed)
});

test('isOpenAt: multiple ranges', () => {
  const split = Array(7).fill('0800-1200,1300-1600');
  assert.equal(isOpenAt(split, 2, 12 * 60 + 30), false);
  assert.equal(isOpenAt(split, 2, 13 * 60 + 30), true);
});

test('isOpenOnDay', () => {
  assert.equal(isOpenOnDay(WEEKDAYS, 5), true);
  assert.equal(isOpenOnDay(WEEKDAYS, 6), false);
  assert.equal(isOpenOnDay(null, 6), null);
});

const STATIONS = [
  ['a', 51.1079, 17.0385, 0, 'Auto-Złom Wrocław', 'ul. Długa 1', '50-001', 'Wrocław', '+48600123456', WEEKDAYS, 'bdo'],
  ['b', 51.759, 19.456, 4, 'Recykling Łódź', 'ul. Kaliska 5', '90-001', 'Łódź', null, null, 'bdo'],
  ['c', 51.12, 17.05, 0, 'Bartex Demontaż', 'ul. Krótka 2', '50-002', 'Wrocław', '71 111 22 33', null, 'www'],
].map(toStation);
const MONDAY_NOON = { day: 0, minutes: 720 };
const NO_FILTERS = { query: '', woj: -1, openNow: false, day: -1, center: null, radiusKm: 25 };
const ids = (result) => result.items.map((item) => item.station.id);

test('toStation reads the optional website (v2) and defaults to null (v1)', () => {
  const v2 = ['x', 52.1, 21.0, 6, 'Test Sp. z o.o.', 'ul. A 1', '00-001', 'Warszawa',
    null, null, 'bdo', 'https://example.com'];
  assert.equal(toStation(v2).website, 'https://example.com');
  assert.equal(toStation(v2.slice(0, 11)).website, null);
});

test('filterStations: diacritic-insensitive, multi-word search', () => {
  assert.deepEqual(ids(filterStations(STATIONS, { ...NO_FILTERS, query: 'lodz' }, MONDAY_NOON)), ['b']);
  assert.deepEqual(ids(filterStations(STATIONS, { ...NO_FILTERS, query: 'wroclaw zlom' }, MONDAY_NOON)), ['a']);
});

test('filterStations: phone digits and postcode', () => {
  assert.deepEqual(ids(filterStations(STATIONS, { ...NO_FILTERS, query: '600 123' }, MONDAY_NOON)), ['a']);
  assert.deepEqual(ids(filterStations(STATIONS, { ...NO_FILTERS, query: '50-002' }, MONDAY_NOON)), ['c']);
});

test('filterStations: voivodeship and radius', () => {
  assert.deepEqual(ids(filterStations(STATIONS, { ...NO_FILTERS, woj: 4 }, MONDAY_NOON)), ['b']);
  const near = filterStations(STATIONS, { ...NO_FILTERS, center: { lat: 51.11, lng: 17.04 }, radiusKm: 10 }, MONDAY_NOON);
  assert.deepEqual(ids(near).sort(), ['a', 'c']);
  assert.ok(near.items.every((item) => item.distance < 10));
});

test('filterStations: hours filters count stations with unknown hours', () => {
  const open = filterStations(STATIONS, { ...NO_FILTERS, openNow: true }, MONDAY_NOON);
  assert.deepEqual(ids(open), ['a']);
  assert.equal(open.missingHours, 2);
  const sunday = filterStations(STATIONS, { ...NO_FILTERS, day: 6 }, MONDAY_NOON);
  assert.deepEqual(ids(sunday), []);
});

test('groupByWoj sorts names with Polish collation', () => {
  const groups = groupByWoj(filterStations(STATIONS, NO_FILTERS, MONDAY_NOON).items, 16);
  assert.equal(groups.length, 16);
  assert.deepEqual(groups[0].map((item) => item.station.id), ['a', 'c']);
  assert.deepEqual(groups[4].map((item) => item.station.id), ['b']);
});
