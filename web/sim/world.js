// The running city without any drawing: one engine and one traffic source per building,
// and the pace from real time to simulated time.
import { Building, createAllocator, LiveTraffic, Phase, PRESETS, SimulationEngine } from '../engine/index.js';
import { LiveMetrics, OverloadDetector } from './metrics.js';

/** A building in the class schema, with the car parameters of config/simulation.json. */
export function buildingConfig({ name = 'Tower', floors = 20, cars = 4 } = {}) {
  const range = { min: 0, max: floors - 1 };
  return {
    building: {
      name, floors: range, metadata: { lobby_floor: 0 },
      elevators: Array.from({ length: cars }, (_, i) => ({
        id: `E${i + 1}`, floors: range, initial_floor: 0, max_weight_kg: 1000, max_persons: 13,
        door_open_s: 2, door_close_s: 2.5, max_speed_floors_per_s: 1, acceleration_floors_per_s2: 0.5,
        boarding_time_s: { mean: 1.2, std: 0.3, min: 0.3 },
      })),
    },
  };
}

/** How far the doors of a car are open at time t: 0 closed, 1 open. */
export function doorOpening(car, t) {
  const share = (total) => (total > 0 ? Math.min(1, Math.max(0, (car.phaseEnd - t) / total)) : 0);
  if (car.phase === Phase.OPEN) return 1;
  if (car.phase === Phase.OPENING) return 1 - share(car.spec.doorOpenS);
  if (car.phase === Phase.CLOSING) return share(car.spec.doorCloseS);
  return 0;
}

/** One traffic source for several copies of a building: every copy gets the same calls. */
export class SharedTraffic {
  constructor(source, copies) {
    this.source = source;
    this._queues = Array.from({ length: copies }, () => []);
  }

  /** What copy k uses as its traffic. */
  reader(k) {
    const queue = this._queues[k];
    return {
      until: (t) => {
        for (const call of this.source.until(t)) for (const q of this._queues) q.push(call);
        let n = 0;
        while (n < queue.length && queue[n].request.timeS <= t) n++;
        return queue.splice(0, n);
      },
    };
  }
}

export class BuildingSim {
  /** @param config simulation JSON of the class schema, parsed
   *  @param traffic a shared source (SharedTraffic.reader) instead of an own one
   *  @param title short name drawn above the building */
  constructor(config, { method = 'weighted', settings = PRESETS.balanced, seed = 1,
                        arrivalsPerMinute = 10, profile = 'mixed', traffic, title = '' } = {}) {
    this.method = method;
    this.title = title;
    this.building = new Building(config);
    this.engine = new SimulationEngine(this.building, createAllocator(method, this.building, { settings }));
    this.traffic = traffic ?? new LiveTraffic(this.building, { seed, arrivalsPerMinute, profile });
    this.metrics = new LiveMetrics(this.engine);
    this.overload = new OverloadDetector();
    this.arrived = 0;
    this.engine.onEvent((e) => { if (e.kind === 'DROPOFF') this.arrived++; });
    this._owed = 0;                          // simulated seconds not run yet, below one step
    this._now = this._poses();
    this._before = this._now;
  }

  /** New weights or detour switch, for the calls from now on (REQ-29). */
  setSettings(settings) {
    this.engine.setAllocator(createAllocator(this.method, this.building, { settings }));
  }

  _poses() {
    const t = this.engine.clockS;
    return this.engine.cars.map((c) => ({ position: c.position, opening: doorOpening(c, t) }));
  }

  /** Run `simS` more seconds. Past `deadline` (performance.now) the rest is dropped:
   *  the building then runs slower instead of freezing the page. */
  advance(simS, deadline = Infinity) {
    advanceTogether([this], simS, deadline);
  }

  _step() {
    const { engine } = this;
    for (const { request, draws } of this.traffic.until(engine.clockS)) engine.addRequest(request, draws);
    engine.step();
    this.metrics.step();
    this.overload.step(engine.clockS, engine.openPassengers, engine.cars.length);
    this._owed -= engine.dtS;
    this._before = this._now;
    this._now = this._poses();
  }

  /** Car position (floors) and door opening between the last two steps, for smooth drawing. */
  pose(i) {
    const a = this._before[i], b = this._now[i], k = Math.min(1, this._owed / this.engine.dtS);
    return { position: a.position + (b.position - a.position) * k,
             opening: a.opening + (b.opening - a.opening) * k };
  }

  /** People now: { waiting, riding, arrived }. */
  counts() {
    const riding = this.engine.cars.reduce((n, c) => n + c.passengers.length, 0);
    return { waiting: this.engine.openPassengers - riding, riding, arrived: this.arrived };
  }
}

/** Advance buildings step by step together. Late work is dropped for all of them alike,
 *  so copies that started together keep the same clock. */
function advanceTogether(sims, simS, deadline) {
  for (const sim of sims) sim._owed += simS;
  while (sims[0]._owed >= sims[0].engine.dtS) {
    if (performance.now() > deadline) {
      for (const sim of sims) sim._owed %= sim.engine.dtS;
      return;
    }
    for (const sim of sims) sim._step();
  }
}

/** All buildings at one pace. */
export class World {
  /** @param speed simulated seconds per real second */
  constructor(sims, { speed = 4, frameBudgetMs = 12 } = {}) {
    this.sims = sims;
    this.speed = speed;
    this.paused = false;
    this.linked = false;                     // true: the buildings keep one common clock
    this.frameBudgetMs = frameBudgetMs;
  }

  /** One frame; returns the simulated seconds asked for. */
  advance(wallS) {
    if (this.paused) return 0;
    const simS = Math.min(wallS, 0.1) * this.speed;       // a hidden tab does not catch up
    const start = performance.now();
    if (this.linked) advanceTogether(this.sims, simS, start + this.frameBudgetMs);
    else this.sims.forEach((sim, i) => {
      sim.advance(simS, start + this.frameBudgetMs * (i + 1) / this.sims.length);
    });
    return simS;
  }
}
