// NFR-10 (TC-053): the JavaScript engine repeats runs of the Python simulator.
// Cases: python -m app.elevator_sim.export_web (format: docs/08 "Parity Case Files").
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { Building, createAllocator, PRESETS, SimulationEngine } from '../engine/index.js';

const DIR = process.env.PARITY_DIR ?? join(import.meta.dirname, 'parity');
const TOLERANCE_S = 1e-6;
const files = readdirSync(DIR).filter((f) => f.endsWith('.json'));
const load = (file) => JSON.parse(readFileSync(join(DIR, file), 'utf8'));

function settingsOf(s) {
  if (!s) return undefined;
  const settings = { floorWeight: s.floor_weight, cabinWeight: s.cabin_weight,
                     allowDetour: s.allow_detour, loadPrice: s.load_price };
  assert.deepEqual({ ...PRESETS[s.preset] }, settings, `preset ${s.preset}`);
  return settings;
}

function replay(c) {
  const building = new Building(c.simulation_config);
  const passengerWeightKg = c.passenger_weight_kg;
  const allocator = (s) => createAllocator(c.method, building, { passengerWeightKg, settings: settingsOf(s) });
  const engine = new SimulationEngine(building, allocator(c.settings),
                                      { dtS: c.time_step_s, passengerWeightKg });
  const events = [];
  engine.onEvent((e) => events.push([e.timeS, e.kind, e.request.id, e.elevatorId, e.floor]));
  for (const [id, timeS, src, dst, ...draws] of c.requests) engine.addRequest({ id, timeS, src, dst }, draws);
  if (c.change) {
    while (engine.clockS < c.change.time_s) engine.step();
    engine.setAllocator(allocator(c.change.settings));
  }
  assert.ok(engine.run(c.requests.at(-1)[1] + 86400), 'the run did not finish');
  return { events, retries: engine.retries };
}

test('there are cases, each preset has one, and full cars cause retries', () => {
  const cases = files.map(load);
  if (process.env.PARITY_DIR) return;             // a part of the sweep
  for (const name of Object.keys(PRESETS)) {
    assert.ok(cases.some((c) => c.settings?.preset === name), `no case for ${name}`);
  }
  assert.ok(cases.some((c) => c.retries.length > 0), 'no full-car case');
});

for (const file of files) {
  test(`same run as Python: ${file}`, (t) => {
    const c = load(file);
    const { events, retries } = replay(c);
    const assigned = (list) => list.filter((e) => e[1] === 'ASSIGN').map((e) => [e[2], e[3]]);
    assert.deepEqual(assigned(events), assigned(c.events), 'allocations');
    assert.deepEqual(events.map((e) => e.slice(1)), c.events.map((e) => e.slice(1)), 'events');
    assert.deepEqual(retries, c.retries, 'retries');
    const worst = events.reduce((m, e, i) => Math.max(m, Math.abs(e[0] - c.events[i][0])), 0);
    assert.ok(worst <= TOLERANCE_S, `event time off by ${worst} s`);
    t.diagnostic(`${assigned(events).length} allocations, ${retries.length} retries, `
                 + `largest time difference ${worst} s`);
  });
}
