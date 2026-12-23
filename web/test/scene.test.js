// The page parts that need no browser: pace, smooth poses, places and light.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CAR, cabinSlot, clockText, daylight, FRONT_Z, PITCH, queueSlot, streetPlaces } from '../scene/layout.js';
import { BuildingSim, buildingConfig, World } from '../sim/world.js';

const make = (options) => new BuildingSim(buildingConfig({ floors: 12, cars: 3 }), options);

test('the frame rate does not change the simulation', () => {
  const run = (fps) => {
    const sim = make({ seed: 3, arrivalsPerMinute: 15 }), events = [];
    sim.engine.onEvent((e) => events.push(`${e.kind} ${e.request.id} ${e.elevatorId} ${e.timeS}`));
    const world = new World([sim], { frameBudgetMs: Infinity });
    while (sim.engine.stepIndex < 6000) world.advance(1 / fps);
    return events.filter((e) => Number(e.split(' ')[3]) < 599);
  };
  const fast = run(60);
  assert.ok(fast.length > 100);
  assert.deepEqual(run(23), fast);
});

test('poses move smoothly, doors stay between closed and open', () => {
  const sim = make({ seed: 2, arrivalsPerMinute: 20 }), last = sim.engine.cars.map((_, i) => sim.pose(i));
  let opened = 0;
  for (let n = 0; n < 20000; n++) {
    sim.advance(0.03);
    last.forEach((a, i) => {
      const b = sim.pose(i);
      assert.ok(Math.abs(b.position - a.position) <= 0.03 + 1e-6, `jump of ${b.position - a.position}`);
      assert.ok(b.opening >= 0 && b.opening <= 1);
      if (b.opening > 0.99) opened++;
      last[i] = b;
    });
  }
  assert.ok(opened > 0);
  const { waiting, riding, arrived } = sim.counts();
  assert.equal(waiting + riding + arrived, sim.engine.passengers.length);
});

test('pause, a hidden tab and a late frame', () => {
  const sim = make(), world = new World([sim], { speed: 10, frameBudgetMs: Infinity });
  world.paused = true;
  assert.equal(world.advance(1), 0);
  assert.equal(sim.engine.clockS, 0);
  world.paused = false;
  world.advance(60);                                       // counts as 0.1 s
  assert.ok(sim.engine.clockS <= 1 + 1e-9);
  const before = sim.engine.stepIndex;
  sim.advance(5, -1);                                      // no time left: dropped, not kept
  assert.equal(sim.engine.stepIndex, before);
  sim.advance(0.1);
  assert.ok(sim.engine.stepIndex - before <= 2);
});

test('places: buildings do not overlap, people stand on the landing or in the car', () => {
  const widths = [8, 14, 20], { total, centres } = streetPlaces(widths);
  for (let i = 1; i < widths.length; i++) {
    assert.ok(centres[i] - centres[i - 1] > (widths[i] + widths[i - 1]) / 2);
  }
  assert.ok(Math.abs(centres[0] - widths[0] / 2 + total / 2) < 1e-9);
  for (let k = 0; k < 100; k++) {
    const q = queueSlot(k), c = cabinSlot(k);
    assert.ok(Math.abs(q.x) < PITCH / 2 && q.z > CAR.d / 2 && q.z < FRONT_Z);
    assert.ok(Math.abs(c.x) < CAR.w / 2 && Math.abs(c.z) < CAR.d / 2);
  }
});

test('light follows the hour without jumps', () => {
  assert.equal(daylight(13).night, 0);
  assert.equal(daylight(2).night, 1);
  assert.deepEqual(daylight(24), daylight(0));
  assert.deepEqual(daylight(-1), daylight(23));
  for (let h = 0; h < 24; h += 0.01) {
    const a = daylight(h), b = daylight(h + 0.01);
    assert.ok(Math.abs(a.night - b.night) < 0.02 && Math.abs(a.sunStrength - b.sunStrength) < 0.03, `${h}`);
  }
  assert.deepEqual([clockText(7.5), clockText(24), clockText(23.999)], ['07:30', '00:00', '23:59']);
});
