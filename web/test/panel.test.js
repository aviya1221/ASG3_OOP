// The control panel's logic without a page: metrics, overload, settings, link, compare mode.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { PRESETS } from '../engine/index.js';
import { City } from '../sim/city.js';
import { summary } from '../sim/metrics.js';
import { defaultState, LIMITS, makeLink, parseLink, presetOf, trafficAt } from '../sim/settings.js';
import { BuildingSim, buildingConfig } from '../sim/world.js';
import { TEXTS } from '../ui/texts.js';

const ROOT = join(import.meta.dirname, '..', '..');

const state = (query) => parseLink(query);
const play = (city, simS) => {
  city.world.frameBudgetMs = Infinity;
  city.world.speed = 10;
  for (let t = 0; t < simS; t++) city.world.advance(0.1);
};
const calls = (sim) => sim.engine.passengers.filter((p) => !p.request.retryOf)
  .map((p) => [p.request.id, p.request.timeS, p.request.src, p.request.dst]);

/** As wrong_way in app/elevator_sim/reorder.py: from the floors at the stop events. */
function wrongWay(passengers) {
  const stops = new Map();
  const add = (p, t, floor) => {
    if (!stops.has(p.elevatorId)) stops.set(p.elevatorId, []);
    stops.get(p.elevatorId).push([t, floor]);
  };
  for (const p of passengers) {
    if (p.pickupS !== null) add(p, p.pickupS, p.request.src);
    if (p.arrivalS !== null) add(p, p.arrivalS, p.request.dst);
  }
  for (const list of stops.values()) list.sort((a, b) => a[0] - b[0]);
  return passengers.filter((p) => {
    if (p.pickupS === null || p.arrivalS === null) return false;
    const path = stops.get(p.elevatorId).filter(([t]) => t >= p.pickupS - 1e-6 && t <= p.arrivalS + 1e-6);
    return path.some(([, f], k) => k > 0 && (f - path[k - 1][1]) * (p.request.dst - p.request.src) < 0);
  }).length;
}

test('live figures equal the figures computed from the passengers', () => {
  for (const [name, profile] of [['balanced', 'mixed'], ['clear_lobby', 'down_peak'], ['smooth_ride', 'mixed']]) {
    const sim = new BuildingSim(buildingConfig({ floors: 20, cars: 4 }),
      { settings: PRESETS[name], profile, arrivalsPerMinute: 18, seed: 4 });
    for (let t = 0; t < 900; t++) sim.advance(1);
    const now = sim.engine.clockS, running = summary([sim.metrics.report()]);
    const waits = sim.engine.passengers.map((p) => (p.arrivalS ?? now) - p.originalCallS);
    const total = waits.reduce((a, w) => a + w, 0);
    assert.ok(Math.abs(running.total - total) < 1e-6, name);
    assert.ok(Math.abs(running.max - Math.max(...waits)) < 1e-6);
    assert.ok(Math.abs(running.mean - running.floor - running.ride) < 1e-9);
    assert.equal(running.calls, waits.length);
    sim.traffic.set({ arrivalsPerMinute: 0 });             // let everyone arrive
    while (sim.engine.openPassengers) sim.advance(1);
    const { wrongWay: n } = sim.metrics.report();
    assert.equal(n, wrongWay(sim.engine.passengers), name);
    assert.equal(n > 0, PRESETS[name].allowDetour, `${name}: ${n} wrong way`);
  }
});

test('a passenger who presses again keeps one wait from the first call', () => {
  const config = buildingConfig({ floors: 12, cars: 1 });
  config.building.elevators[0].max_persons = 2;
  const sim = new BuildingSim(config, { method: 'best_insertion', profile: 'down_peak', arrivalsPerMinute: 9, seed: 2 });
  for (let t = 0; t < 600; t++) sim.advance(1);
  assert.ok(sim.engine.retries.length > 0);
  const firsts = calls(sim), { calls: n, total } = summary([sim.metrics.report()]);
  assert.equal(n, firsts.length);
  const last = new Map(sim.engine.passengers.map((p) => [p.request.id.split('.')[0], p]));
  const expected = [...last.values()].reduce((a, p) => a + (p.arrivalS ?? sim.engine.clockS) - p.originalCallS, 0);
  assert.ok(Math.abs(total - expected) < 1e-6);
});

test('overload sign: on when calls outrun the cars, off after the queue is gone, never at normal load', () => {
  const run = (rate) => {
    const sim = new BuildingSim(buildingConfig({ floors: 14, cars: 2 }), { arrivalsPerMinute: rate, seed: 1 });
    let seen = false;
    for (let t = 0; t < 900; t++) {
      sim.advance(1);
      seen ||= sim.overload.on;
    }
    return { sim, seen };
  };
  assert.equal(run(6).seen, false);
  const { sim } = run(22);
  assert.equal(sim.overload.on, true);
  sim.traffic.set({ arrivalsPerMinute: 0 });
  for (let t = 0; t < 1500; t++) sim.advance(1);
  assert.equal(sim.overload.on, false);
});

test('traffic and settings change without a restart; structure restarts one building', () => {
  const city = new City(state('?buildings=3&rate=12')), first = city.sims.slice();
  play(city, 200);
  const before = calls(first[0]).length, planned = first[0].engine.passengers.map((p) => p.elevatorId);
  city.setSettings(0, PRESETS.smooth_ride);
  city.setTraffic(0, { traffic: 'evening', rate: 30 });
  assert.deepEqual(city.sims, first);
  assert.deepEqual(first[0].engine.allocator.settings, { ...PRESETS.smooth_ride });
  assert.deepEqual(first[1].engine.allocator.settings, { ...PRESETS.balanced });
  assert.equal(first[0].traffic.profile, 'down_peak');
  assert.equal(first[1].traffic.arrivalsPerMinute, 12);
  play(city, 200);
  assert.ok(calls(first[0]).length - before > before);
  assert.deepEqual(first[0].engine.passengers.slice(0, planned.length).map((p) => p.elevatorId), planned);
  city.setSettings(-1, { allowDetour: true });
  assert.ok(city.sims.every((s) => s.engine.allocator.settings.allowDetour));

  city.setStructure(1, { floors: 33 });
  assert.equal(city.sims[0], first[0]);
  assert.equal(city.sims[2], first[2]);
  assert.notEqual(city.sims[1], first[1]);
  assert.equal(city.sims[1].building.floors.length, 33);
  const again = city.sims[1];
  city.setStructure(1, { floors: 33 });                    // nothing new: no restart
  assert.equal(city.sims[1], again);
  city.setBuildingCount(6);
  assert.equal(city.sims.length, 6);
  assert.equal(city.sims[1], again);
  city.setBuildingCount(1);
  assert.deepEqual(city.sims, [first[0]]);
});

test('compare mode: same passengers, one clock, own settings', () => {
  const city = new City(state('?buildings=2&rate=16')), street = city.sims.slice();
  play(city, 30);
  const clock = street[0].engine.clockS;
  city.startCompare(0, [PRESETS.balanced, PRESETS.clear_lobby, PRESETS.smooth_ride]);
  play(city, 300);
  city.setTraffic(-1, { traffic: 'noon', rate: 24 });
  city.setSettings(-1, PRESETS.classic);                   // ignored: it would make all copies alike
  play(city, 300);
  const [a, b, c] = city.sims;
  assert.ok(calls(a).length > 100);
  assert.deepEqual(calls(b), calls(a));
  assert.deepEqual(calls(c), calls(a));
  assert.equal(b.engine.clockS, a.engine.clockS);
  const figures = city.sims.map((s) => summary([s.metrics.report()]));
  assert.notEqual(figures[0].total, figures[1].total);
  assert.equal(figures[2].wrongWay, 0);
  assert.equal(figures[0].calls, figures[1].calls);
  city.world.frameBudgetMs = -1;                           // no time: all copies drop the same steps
  city.world.advance(0.1);
  assert.equal(b.engine.clockS, a.engine.clockS);
  city.setSettings(1, PRESETS.classic);
  assert.equal(city.sims[1], b);
  city.setCopies(4);
  assert.equal(city.sims.length, 4);
  assert.equal(new Set(city.compare.copies.map(presetOf)).size, 4);
  city.stopCompare();
  assert.deepEqual(city.sims, street);
  assert.equal(street[0].engine.clockS, clock);            // the city waited
  assert.equal(street[0].traffic.profile, 'mixed');        // and follows the traffic choice
});

test('a full day goes through every kind of traffic', () => {
  const b = { traffic: 'day', rate: 20 }, seen = new Set();
  for (let h = 0; h < 24; h += 0.25) {
    const { profile, arrivalsPerMinute: r } = trafficAt(b, h);
    seen.add(profile);
    assert.ok(r > 0 && r <= 20);
  }
  assert.equal(seen.size, 4);
  assert.deepEqual(trafficAt(b, 8), { profile: 'up_peak', arrivalsPerMinute: 20 });
  assert.equal(trafficAt(b, 17).profile, 'down_peak');
  const city = new City(state('?buildings=1&hour=8'));
  city.setTraffic(0, { traffic: 'day' });
  city.setHour(17);
  assert.equal(city.sims[0].traffic.profile, 'down_peak');
});

test('the link keeps every setting, and a broken link gives valid ones', () => {
  const s = defaultState();
  s.buildings[1] = { floors: 41, cars: 7, traffic: 'day', rate: 33.5,
                     settings: { ...PRESETS.balanced, floorWeight: 0.35, cabinWeight: 0.8, allowDetour: false } };
  Object.assign(s, { speed: 0.5, hour: 17.5, lang: 'he',
                     compare: { index: 1, copies: [PRESETS.clear_lobby, PRESETS.smooth_ride, PRESETS.classic] } });
  assert.deepEqual(parseLink(makeLink(s)), s);
  assert.deepEqual(parseLink(''), defaultState());
  assert.deepEqual(state('?buildings=2&floors=30&cars=3&rate=7').buildings.map((b) => [b.floors, b.cars, b.rate]),
                   [[30, 3, 7], [30, 3, 7]]);
  const bad = parseLink('?b=999_-4_toString_x_9_0_z&b=&compare=7&c=1_1_1&c=1_1_0&speed=-3&hour=zz&lang=<b>');
  assert.equal(bad.compare, null);
  assert.equal(bad.lang, null);
  for (const b of bad.buildings) {
    for (const [key, name] of [['floors', 'floors'], ['cars', 'cars'], ['rate', 'rate']]) {
      assert.ok(b[key] >= LIMITS[name][0] && b[key] <= LIMITS[name][1], `${key} ${b[key]}`);
    }
  }
  new City(bad);                                           // and the city can start with them
});

test('presets are recognised by the ratio of their weights', () => {
  for (const [name, p] of Object.entries(PRESETS)) assert.equal(presetOf(p), name);
  assert.equal(presetOf({ floorWeight: 1, cabinWeight: 1, allowDetour: true }), 'balanced');
  assert.equal(presetOf({ floorWeight: 1, cabinWeight: 0.3, allowDetour: true }), null);
});

test('both languages have the same texts, and the page uses only texts that exist', () => {
  const shape = (v) => (Array.isArray(v) ? v.length : typeof v === 'object'
    ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, shape(x)])) : typeof v);
  assert.deepEqual(shape(TEXTS.he), shape(TEXTS.en));
  const html = readFileSync(join(ROOT, 'web', 'index.html'), 'utf8');
  for (const [, name] of html.matchAll(/data-t="(\w+)"/g)) assert.equal(typeof TEXTS.en[name], 'string', name);
});

test('the preset texts agree with the measured results', () => {
  const rows = readFileSync(join(ROOT, 'results', 'evaluation', 'weighted.md'), 'utf8').split('\n')
    .map((l) => l.split('|').map((c) => c.trim()));
  /** Preset against Balanced in %, mean over the four traffic types, at 10 and at 20 calls per minute. */
  const change = (preset, column) => [10, 20].map((rate) => {
    const sum = (name) => {
      const found = rows.filter((r) => r[1]?.endsWith(` ${rate}/min`) && r[2] === `\`weighted_${name}\`` && r.length > 10);
      assert.equal(found.length, 4);
      return found.reduce((a, r) => a + Number(r[column].replace(',', '')), 0);
    };
    return Math.round(100 * (sum(preset) / sum('balanced') - 1));
  });
  const W = 3, FLOOR = 6, RIDE = 7, WRONG = 11;
  const says = (preset, ...numbers) => {
    for (const { presetHelp } of Object.values(TEXTS)) {
      assert.deepEqual(presetHelp[preset].match(/\d+/g).map(Number), numbers, preset);
    }
  };
  const size = (list) => list.map(Math.abs);
  for (const p of ['clear_lobby', 'smooth_ride', 'classic']) assert.ok(change(p, W).every((x) => x > 0), p);
  assert.deepEqual(change('clear_lobby', FLOOR).map(Math.sign), [-1, -1]);
  says('clear_lobby', ...size(change('clear_lobby', FLOOR)), ...change('clear_lobby', RIDE));
  assert.deepEqual(change('smooth_ride', RIDE).map(Math.sign), [-1, -1]);
  says('smooth_ride', ...size(change('smooth_ride', RIDE)), ...change('smooth_ride', FLOOR));
  assert.deepEqual(change('smooth_ride', WRONG), [-100, -100]);
  assert.deepEqual(change('classic', WRONG), [-100, -100]);
  assert.deepEqual(change('classic', W), [1, 1]);
});
