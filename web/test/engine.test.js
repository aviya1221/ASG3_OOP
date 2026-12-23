// Unit tests of web/engine/ for what the parity cases do not show:
// Python arithmetic, the building checks, live traffic and changes during a run.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { Building, createAllocator, LiveTraffic, methodNames, PRESETS, PROFILES, SimulationEngine }
  from '../engine/index.js';
import { floorDiv, pyRound, pySum } from '../engine/pymath.js';

const ROOT = join(import.meta.dirname, '..', '..');
const tower = (change = {}) => {
  const config = JSON.parse(readFileSync(join(ROOT, 'config', 'simulation.json'), 'utf8'));
  for (const e of config.building.elevators) Object.assign(e, change);
  return config;
};

/** Run `minutes` of live traffic; `each(engine, traffic)` runs before every step. */
function runLive(engine, traffic, minutes, each = () => {}) {
  const events = [];
  engine.onEvent((e) => events.push(e));
  while (engine.clockS < minutes * 60) {
    each(engine, traffic);
    for (const { request, draws } of traffic.until(engine.clockS)) engine.addRequest(request, draws);
    engine.step();
  }
  assert.ok(engine.run(minutes * 60 + 7200), 'passengers left behind');
  return events;
}

test('Python arithmetic', () => {
  assert.deepEqual([0.5, 1.5, 2.5, -0.5, -1.5, 2.4, 2.6].map(pyRound), [0, 2, 2, 0, -2, 2, 3]);
  assert.equal(pySum(Array(10).fill(0.1)), 1);          // a plain loop gives 0.9999999999999999
  assert.equal(floorDiv(1000, 75), 13);
  assert.equal(floorDiv(1, 0.1), 9);                    // as in Python: 0.1 is a little above 1/10
});

test('no engine file uses the page or a library', () => {
  const dir = join(ROOT, 'web', 'engine');
  for (const f of readdirSync(dir)) {
    const code = readFileSync(join(dir, f), 'utf8');
    assert.doesNotMatch(code, /\b(document|window|THREE)\s*\./, f);
    for (const [, from] of code.matchAll(/from '([^']+)'/g)) assert.match(from, /^\.\//, f);
  }
});

test('a wrong building or setting is refused', () => {
  const twice = tower({ id: 'E1' });
  assert.throws(() => new Building(twice), /duplicate/);
  assert.throws(() => new Building(tower({ initial_floor: 99 })), /initial_floor/);
  assert.throws(() => new Building(tower({ floors: [0, 99] })), /outside/);
  const b = new Building(tower());
  assert.throws(() => createAllocator('magic', b), /unknown allocation method/);
  for (const settings of [{ floorWeight: 0 }, { cabinWeight: 1.5 }, { loadPrice: -1 }]) {
    assert.throws(() => createAllocator('weighted', b, { settings }), RangeError);
  }
  assert.throws(() => new LiveTraffic(b, { arrivalsPerMinute: -1 }), RangeError);
  assert.throws(() => new LiveTraffic(b, { profile: 'lunch' }), /unknown profile/);
  assert.throws(() => new LiveTraffic(b, { lobbyShare: 2 }), RangeError);
});

test('live traffic: same seed, same calls, whatever the step size', () => {
  const b = new Building(tower());
  const whole = new LiveTraffic(b, { seed: 5 }).until(3600);
  const stepped = new LiveTraffic(b, { seed: 5 }), calls = [];
  for (let i = 1; i <= 36000; i++) calls.push(...stepped.until(i / 10));
  assert.equal(calls.length, whole.length);
  calls.forEach((c, i) => {
    const w = whole[i];
    assert.ok(Math.abs(c.request.timeS - w.request.timeS) < 1e-6);
    assert.deepEqual([c.request.src, c.request.dst, ...c.draws], [w.request.src, w.request.dst, ...w.draws]);
  });
  assert.notDeepEqual(new LiveTraffic(b, { seed: 6 }).until(3600), whole);
});

test('live traffic: rate, shares and draws match the traffic model of doc 08', () => {
  const b = new Building(tower()), n = 20000;
  const expected = { up_peak: [0.85, 0.10], down_peak: [0.10, 0.85], mixed: [0.45, 0.45],
                     inter_floor: [1 / 20, 1 / 20] };       // lobby is one of 20 uniform floors
  for (const profile of PROFILES) {
    const calls = new LiveTraffic(b, { seed: 3, arrivalsPerMinute: 60, profile }).until(n);
    assert.ok(Math.abs(calls.length / n - 1) < 0.04, `${profile}: ${calls.length} calls`);
    const share = (test) => calls.filter(({ request }) => test(request)).length / calls.length;
    assert.ok(Math.abs(share((r) => r.src === 0) - expected[profile][0]) < 0.02, profile);
    assert.ok(Math.abs(share((r) => r.dst === 0) - expected[profile][1]) < 0.02, profile);
    assert.equal(share((r) => r.src === r.dst), 0);
    const z = calls.flatMap((c) => c.draws), mean = z.reduce((a, x) => a + x, 0) / z.length;
    const variance = z.reduce((a, x) => a + (x - mean) ** 2, 0) / z.length;
    assert.ok(Math.abs(mean) < 0.03 && Math.abs(variance - 1) < 0.05, `${mean} ${variance}`);
  }
});

test('live traffic: rate and profile change during the run', () => {
  const traffic = new LiveTraffic(new Building(tower()), { seed: 2, arrivalsPerMinute: 6 });
  const slow = traffic.until(6000).length;
  traffic.set({ arrivalsPerMinute: 0 });
  assert.equal(traffic.until(12000).length, 0);
  traffic.set({ arrivalsPerMinute: 60, profile: 'up_peak', lobbyShare: 1 });
  const fast = traffic.until(18000);
  assert.ok(Math.abs(slow - 600) < 100 && Math.abs(fast.length - 6000) < 320, `${slow} ${fast.length}`);
  assert.ok(fast.every(({ request }) => request.src === 0 && request.timeS > 12000));
});

test('settings change during a run: only later calls are affected, nobody is lost', () => {
  const b = new Building(tower());
  const make = (preset) => createAllocator('weighted', b, { settings: PRESETS[preset] });
  const run = (each) => runLive(new SimulationEngine(b, make('balanced')),
                                new LiveTraffic(b, { seed: 4, arrivalsPerMinute: 20 }), 20, each);
  const plain = run();
  const changed = run((engine) => {
    if (engine.stepIndex === 6000) {
      const before = JSON.stringify(engine.snapshot());
      engine.setAllocator(make('smooth_ride'));
      assert.equal(JSON.stringify(engine.snapshot()), before);        // planned stops stay
    }
  });
  const until = (events) => events.filter((e) => e.timeS < 599.9);
  assert.deepEqual(until(changed), until(plain));
  assert.notDeepEqual(changed, plain);
  for (const events of [plain, changed]) {
    const byRequest = Map.groupBy(events, (e) => e.request.id);
    for (const [id, list] of byRequest) {
      assert.deepEqual(list.map((e) => e.kind), ['ASSIGN', 'PICKUP', 'DROPOFF'], id);
      assert.equal(new Set(list.map((e) => e.elevatorId)).size, 1, id);
      assert.deepEqual(list.slice(1).map((e) => e.floor), [list[0].request.src, list[0].request.dst], id);
    }
  }
});

test('every method keeps the capacity; a retry keeps the first call time', () => {
  const b = new Building(tower({ max_persons: 2 }));
  let retries = 0;
  for (const name of methodNames()) {
    const engine = new SimulationEngine(b, createAllocator(name, b));
    const check = (e) => e.cars.forEach((c) => assert.ok(c.passengers.length <= 2, name));
    runLive(engine, new LiveTraffic(b, { seed: 9, profile: 'up_peak' }), 5, check);
    const calls = new Map(engine.passengers.map((p) => [p.request.id, p]));
    for (const [id, old] of engine.retries) {
      assert.equal(calls.get(id).originalCallS, calls.get(old).originalCallS);
      assert.ok(calls.get(id).request.timeS > calls.get(old).request.timeS);
    }
    const arrived = engine.passengers.filter((p) => p.arrivalS !== null);
    assert.equal(arrived.length, engine.passengers.length - engine.retries.length);
    assert.ok(arrived.every((p) => p.waitingTime() > 0));
    retries += engine.retries.length;
  }
  assert.ok(retries > 0);
});
