// The official method `weighted` (port of app/elevator_sim/weighted.py; docs/07 ADR-7).
import { COST_EPS, RouteAllocator, stopTimes } from './allocation.js';
import { applyInsertion, candidateInsertions, planInsertion, routeOk, wrongWayFloors } from './route.js';

export const DEFAULT_SETTINGS = Object.freeze(
  { floorWeight: 0.5, cabinWeight: 0.5, allowDetour: true, loadPrice: 0.25 });

/** The named settings of ADR-7; the parity test compares them with Python's. */
export const PRESETS = Object.freeze({
  balanced: DEFAULT_SETTINGS,
  clear_lobby: Object.freeze({ ...DEFAULT_SETTINGS, floorWeight: 1, cabinWeight: 0.6 }),
  smooth_ride: Object.freeze({ ...DEFAULT_SETTINGS, floorWeight: 0.6, cabinWeight: 1, allowDetour: false }),
  classic: Object.freeze({ ...DEFAULT_SETTINGS, allowDetour: false }),
});

/** The two weights scaled to sum to 2; only their ratio matters (doc 05). */
export function normalize(floorWeight, cabinWeight) {
  const scale = 2 / (floorWeight + cabinWeight);
  return [floorWeight * scale, cabinWeight * scale];
}

/** Highest load while the new passenger is on board. */
function peakLoad(load, stops, kOn, kOff) {
  let peak = 0;
  for (let i = 0; i < kOff; i++) {
    load += stops[i].on - stops[i].off;
    if (i >= kOn && load > peak) peak = load;
  }
  return peak;
}

export class WeightedAllocator extends RouteAllocator {
  static NAME = 'weighted';

  constructor(building, passengerWeightKg, settings = {}) {
    super(building, passengerWeightKg);
    this.settings = { ...DEFAULT_SETTINGS, ...settings };
    const { floorWeight, cabinWeight, loadPrice } = this.settings;
    for (const w of [floorWeight, cabinWeight]) {
      if (!(w >= 0.1 && w <= 1)) throw new RangeError('weights must be from 0.1 to 1');
    }
    if (!(loadPrice >= 0)) throw new RangeError('loadPrice must be >= 0');
    [this.pFloor, this.pCabin] = normalize(floorWeight, cabinWeight);
  }

  /** mu: seconds of score per second of route time added to a car. */
  price(state) {
    let people = 0;
    for (const c of state.cars) {
      people += c.load;
      for (const q of c.stops) people += q.on;
    }
    return this.settings.loadPrice * people / state.cars.length;
  }

  /** Weighted time of the car's planned passengers from now on, plus the priced route time. */
  routeScore(spec, position, stops, mu) {
    if (!stops.length) return 0;
    const times = stopTimes(spec, position, stops, 0);
    const gap = this.pFloor - this.pCabin;
    let score = 0;
    stops.forEach((q, i) => { score += times[i] * (gap * q.on + this.pCabin * q.off); });
    const q = stops[stops.length - 1];
    const end = times[times.length - 1] + spec.doorOpenS + spec.boardingMeanS * (q.on + q.off)
      + spec.doorCloseS;
    return score + mu * end;
  }

  /** Cheapest insertion into this car: { ins, score, feasible }. */
  best(request, car, mu) {
    const { src, dst } = request, old = car.stops;
    const spec = this.building.spec(car.id);
    const cap = spec.capacityPersons(this.weight);
    const base = this.routeScore(spec, car.position, old, mu);
    const limit = this.settings.allowDetour ? Infinity : wrongWayFloors(car, old) + COST_EPS;
    let best = null;
    const consider = (ins) => {
      const { route, kOn, kOff } = applyInsertion(old, ins, src, dst);
      if (!routeOk(car, old, route, ins)) return;
      if (limit !== Infinity && wrongWayFloors(car, route) > limit) return;       // direction rule
      const feasible = peakLoad(car.load, route, kOn, kOff) <= cap;
      if (best && best.feasible && !feasible) return;
      const score = this.routeScore(spec, car.position, route, mu) - base;
      if (!best || feasible !== best.feasible || score < best.score - COST_EPS) {
        best = { ins, score, feasible };
      }
    };
    consider(planInsertion(old, car.direction, car.nextFloor, src, dst));  // first: a tie keeps it
    for (const ins of candidateInsertions(old, src, dst)) consider(ins);
    return best;                   // never null: both stops at the end of the route always pass
  }

  evaluate(request, car, state) {
    return this.best(request, car, this.price(state));
  }

  /** The stop order the car drives: the insertion scored for the same snapshot. */
  planner(car, request, state) {
    return this.best(request, car, this.price(state)).ins;
  }
}
