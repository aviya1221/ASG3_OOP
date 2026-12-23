// The choices of the control panel as plain data, and the link that keeps them.
import { DEFAULT_SETTINGS, PRESETS } from '../engine/index.js';

export const LIMITS = Object.freeze({
  buildings: [1, 6], floors: [5, 60], cars: [1, 8], rate: [0, 60], weight: [0.1, 1],
  speed: [0.25, 32], hour: [0, 24], copies: [2, 4],
});

/** Traffic choices: name -> engine profile; `day` changes with the hour. */
export const TRAFFIC = Object.freeze({
  morning: 'up_peak', noon: 'mixed', evening: 'down_peak', floors: 'inter_floor', day: null });

const DEFAULT_CITY = [
  { floors: 20, cars: 4, traffic: 'morning', rate: 12 },             // offices
  { floors: 14, cars: 2, traffic: 'evening', rate: 5 },              // homes
  { floors: 26, cars: 5, traffic: 'noon', rate: 14 },                // hotel
  { floors: 11, cars: 3, traffic: 'floors', rate: 10 },              // hospital
];
export const defaultBuilding = (i) => ({ ...DEFAULT_CITY[i % DEFAULT_CITY.length], settings: DEFAULT_SETTINGS });
export const defaultState = () => ({
  buildings: DEFAULT_CITY.map((_, i) => defaultBuilding(i)), compare: null, speed: 4, hour: 8, lang: null });

// hour from which it holds, profile, share of the chosen rate
const DAY = [[0, 'mixed', 0.1], [6.5, 'up_peak', 0.5], [7.5, 'up_peak', 1], [9.5, 'inter_floor', 0.5],
             [12, 'mixed', 0.8], [14, 'inter_floor', 0.5], [16, 'down_peak', 1], [19, 'down_peak', 0.4],
             [22, 'mixed', 0.1]];

/** Engine traffic of a building at an hour: { profile, arrivalsPerMinute }. */
export function trafficAt({ traffic, rate }, hour) {
  if (traffic !== 'day') return { profile: TRAFFIC[traffic], arrivalsPerMinute: rate };
  const [, profile, share] = DAY.findLast(([from]) => from <= hour);
  return { profile, arrivalsPerMinute: rate * share };
}

/** Name of the preset with these settings, or null. Only the ratio of the weights counts. */
export function presetOf({ floorWeight, cabinWeight, allowDetour }) {
  const found = Object.entries(PRESETS).find(([, p]) => p.allowDetour === allowDetour
    && Math.abs(p.floorWeight * cabinWeight - p.cabinWeight * floorWeight) < 1e-9);
  return found ? found[0] : null;
}

const encode = (s) => [s.floorWeight, s.cabinWeight, s.allowDetour ? 1 : 0].join('_');

/** Settings from the texts of a link; a missing or wrong part gets its default. */
function decode([floor, cabin, detour]) {
  return Object.freeze({ ...DEFAULT_SETTINGS, floorWeight: limited(floor, 'weight', DEFAULT_SETTINGS.floorWeight),
                         cabinWeight: limited(cabin, 'weight', DEFAULT_SETTINGS.cabinWeight),
                         allowDetour: detour !== '0' });
}

function limited(text, name, fallback) {
  const v = Number.parseFloat(text), [low, high] = LIMITS[name];
  return Number.isFinite(v) ? Math.min(high, Math.max(low, v)) : fallback;
}
const whole = (...args) => Math.round(limited(...args));

/** Address -> state. `b` describes one building each; without it the short options of
 *  web/README.md (buildings, floors, cars, rate) change the default city. */
export function parseLink(search) {
  const query = new URLSearchParams(search), state = defaultState();
  const full = query.getAll('b').slice(0, LIMITS.buildings[1]);
  const count = full.length || whole(query.get('buildings'), 'buildings', state.buildings.length);
  state.buildings = Array.from({ length: count }, (_, i) => {
    const d = defaultBuilding(i), p = full[i]?.split('_');
    if (!p) {
      return { ...d, floors: whole(query.get('floors'), 'floors', d.floors),
               cars: whole(query.get('cars'), 'cars', d.cars), rate: limited(query.get('rate'), 'rate', d.rate) };
    }
    return { floors: whole(p[0], 'floors', d.floors), cars: whole(p[1], 'cars', d.cars),
             traffic: Object.hasOwn(TRAFFIC, p[2]) ? p[2] : d.traffic, rate: limited(p[3], 'rate', d.rate),
             settings: decode(p.slice(4)) };
  });
  const copies = query.getAll('c').slice(0, LIMITS.copies[1]).map((c) => decode(c.split('_')));
  const index = Number(query.get('compare') ?? NaN);
  if (copies.length >= LIMITS.copies[0] && Number.isInteger(index) && state.buildings[index]) {
    state.compare = { index, copies };
  }
  state.speed = limited(query.get('speed'), 'speed', state.speed);
  state.hour = limited(query.get('hour'), 'hour', state.hour);
  if (['he', 'en'].includes(query.get('lang'))) state.lang = query.get('lang');
  return state;
}

/** State -> address (from the question mark on). */
export function makeLink({ buildings, compare, speed, hour, lang }) {
  const query = new URLSearchParams();
  for (const b of buildings) query.append('b', [b.floors, b.cars, b.traffic, b.rate, encode(b.settings)].join('_'));
  if (compare) {
    query.set('compare', compare.index);
    for (const c of compare.copies) query.append('c', encode(c));
  }
  query.set('speed', speed);
  query.set('hour', Math.round(hour * 10) / 10);
  if (lang) query.set('lang', lang);
  return `?${query}`;
}
