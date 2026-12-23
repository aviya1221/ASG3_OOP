// Allocation methods behind one interface: allocate(request, state) -> elevator id
// (port of app/elevator_sim/allocation.py; docs/07). A state is
// { timeS, cars: [{ id, position, nextFloor, direction, load, stops }] }.
import { applyInsertion, planInsertion } from './route.js';

export const COST_EPS = 1e-6;      // seconds (ADR-5)

/** Estimated arrival time at every stop. */
export function stopTimes(spec, position, stops, t) {
  const times = [];
  let prev = position, dwell = 0, clock = t;
  for (const q of stops) {
    clock += dwell + spec.travelTime(prev, q.floor);
    times.push(clock);
    dwell = spec.doorOpenS + spec.boardingMeanS * (q.on + q.off) + spec.doorCloseS;
    prev = q.floor;
  }
  return times;
}

/** Shared decision loop; subclasses give `score` (or replace `evaluate`). */
export class RouteAllocator {
  constructor(building, passengerWeightKg) {
    this.building = building;
    this.weight = passengerWeightKg;
  }

  name() {
    return this.constructor.NAME;
  }

  /** { score, feasible } of giving the request to this car. */
  evaluate(request, car, _state) {
    const spec = this.building.spec(car.id);
    const ins = planInsertion(car.stops, car.direction, car.nextFloor, request.src, request.dst);
    const plan = applyInsertion(car.stops, ins, request.src, request.dst);
    let load = car.load;
    for (let i = 0; i <= plan.kOn; i++) load += plan.route[i].on - plan.route[i].off;
    return { score: this.score(request, car, spec, plan),
             feasible: load <= spec.capacityPersons(this.weight) };
  }

  allocate(request, state) {
    let best = null, bestCost = Infinity, fallback = null, fallbackCost = Infinity;
    for (const car of state.cars) {                       // building order
      const spec = this.building.spec(car.id);
      if (!(spec.serves(request.src) && spec.serves(request.dst))) continue;
      const { score, feasible } = this.evaluate(request, car, state);
      if (feasible) {
        if (score < bestCost - COST_EPS) [best, bestCost] = [car.id, score];
      } else if (score < fallbackCost - COST_EPS) [fallback, fallbackCost] = [car.id, score];
    }
    const chosen = best ?? fallback;
    if (chosen === null) throw new Error(`no car serves floors ${request.src} and ${request.dst}`);
    return chosen;
  }
}

/** Floors driven along the route until the car stops at src (baseline). */
export class NearestCarAllocator extends RouteAllocator {
  static NAME = 'nearest_car';

  score(request, car, spec, { route, kOn }) {
    let dist = 0, prev = car.position;
    for (let i = 0; i <= kOn; i++) {
      dist += Math.abs(route[i].floor - prev);
      prev = route[i].floor;
    }
    return dist;
  }
}

/** Estimated time until the doors open at src (baseline). */
export class EtaAllocator extends RouteAllocator {
  static NAME = 'eta';

  score(request, car, spec, { route, kOn }) {
    return stopTimes(spec, car.position, route, request.timeS)[kOn] + spec.doorOpenS - request.timeS;
  }
}

/** Best Insertion with the cost Delta W (ADR-1). */
export class BestInsertionAllocator extends RouteAllocator {
  static NAME = 'best_insertion';

  score(request, car, spec, { route, kOff, posInNew }) {
    const t = request.timeS;
    const before = stopTimes(spec, car.position, car.stops, t);
    const after = stopTimes(spec, car.position, route, t);
    let cost = after[kOff] - t;                                            // new passenger
    car.stops.forEach((q, k) => { cost += q.off * (after[posInNew[k]] - before[k]); });
    return cost;
  }
}
