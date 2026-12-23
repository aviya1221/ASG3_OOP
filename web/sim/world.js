// The running city without any drawing: one engine and one traffic source per building,
// and the pace from real time to simulated time.
import { Building, createAllocator, LiveTraffic, Phase, PRESETS, SimulationEngine } from '../engine/index.js';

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

export class BuildingSim {
  /** @param config simulation JSON of the class schema, parsed */
  constructor(config, { method = 'weighted', settings = PRESETS.balanced, seed = 1,
                        arrivalsPerMinute = 10, profile = 'mixed' } = {}) {
    this.building = new Building(config);
    this.engine = new SimulationEngine(this.building, createAllocator(method, this.building, { settings }));
    this.traffic = new LiveTraffic(this.building, { seed, arrivalsPerMinute, profile });
    this.arrived = 0;
    this.engine.onEvent((e) => { if (e.kind === 'DROPOFF') this.arrived++; });
    this._owed = 0;                          // simulated seconds not run yet, below one step
    this._now = this._poses();
    this._before = this._now;
  }

  _poses() {
    const t = this.engine.clockS;
    return this.engine.cars.map((c) => ({ position: c.position, opening: doorOpening(c, t) }));
  }

  /** Run `simS` more seconds. Past `deadline` (performance.now) the rest is dropped:
   *  the building then runs slower instead of freezing the page. */
  advance(simS, deadline = Infinity) {
    const { engine } = this, dt = engine.dtS;
    this._owed += simS;
    while (this._owed >= dt) {
      if (performance.now() > deadline) {
        this._owed %= dt;
        break;
      }
      for (const { request, draws } of this.traffic.until(engine.clockS)) engine.addRequest(request, draws);
      engine.step();
      this._owed -= dt;
      this._before = this._now;
      this._now = this._poses();
    }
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

/** All buildings at one pace. */
export class World {
  /** @param speed simulated seconds per real second */
  constructor(sims, { speed = 4, frameBudgetMs = 12 } = {}) {
    this.sims = sims;
    this.speed = speed;
    this.paused = false;
    this.frameBudgetMs = frameBudgetMs;
  }

  /** One frame; returns the simulated seconds asked for. */
  advance(wallS) {
    if (this.paused) return 0;
    const simS = Math.min(wallS, 0.1) * this.speed;       // a hidden tab does not catch up
    const start = performance.now();
    this.sims.forEach((sim, i) => {
      sim.advance(simS, start + this.frameBudgetMs * (i + 1) / this.sims.length);
    });
    return simS;
  }
}
