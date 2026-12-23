// Simulation engine: cars, passengers, events and the fixed-step loop
// (port of app/elevator_sim/engine.py). No display code: a view reads
// `engine.cars` and `engine.snapshot()` and never changes them.
import { pySum } from './pymath.js';
import { EPS, nextStoppableFloor, planInsertion, travelDirection } from './route.js';

export const Phase = Object.freeze(
  { IDLE: 'idle', MOVING: 'moving', OPENING: 'opening', OPEN: 'open', CLOSING: 'closing' });

/** A request is { id, timeS, src, dst, retryOf? }; draws are the two standard-normal
 *  values [board, leave] of its passenger. */
export class Passenger {
  constructor(request, originalCallS, elevatorId, boardS, leaveS) {
    this.request = request;
    this.originalCallS = originalCallS;
    this.elevatorId = elevatorId;
    this.boardS = boardS;
    this.leaveS = leaveS;
    this.pickupS = null;
    this.arrivalS = null;
    this.refusedS = null;          // time the car was full at the pickup
  }

  /** Call (of the first request in the retry chain) to arrival (doc 05), without weights. */
  waitingTime() {
    return this.arrivalS - this.originalCallS;
  }
}

/** One trip toward a target floor: accelerate, cruise, brake to rest. */
class Leg {
  constructor(t0, x0, v0, target, vmax, a) {
    this.t0 = t0;
    this.x0 = x0;
    this.target = target;
    this.dir = target > x0 ? 1 : -1;
    const dist = Math.abs(target - x0);
    const vp = Math.max(v0, Math.min(vmax, Math.sqrt(a * dist + v0 * v0 / 2)));
    const d1 = (vp * vp - v0 * v0) / (2 * a);
    const d3 = vp * vp / (2 * a);
    const d2 = Math.max(0, dist - d1 - d3);
    this.segments = [[(vp - v0) / a, v0, a], [vp > 0 ? d2 / vp : 0, vp, 0], [vp / a, vp, -a]];
    this.end = t0 + pySum(this.segments.map((s) => s[0]));
  }

  /** [position, speed] at time t. */
  at(t) {
    if (t >= this.end) return [this.target, 0];
    let tau = t - this.t0, x = 0;
    for (const [dur, v, acc] of this.segments) {
      if (tau <= dur) return [this.x0 + this.dir * (x + v * tau + 0.5 * acc * tau * tau), v + acc * tau];
      x += v * dur + 0.5 * acc * dur * dur;
      tau -= dur;
    }
    return [this.target, 0];
  }
}

export class ElevatorCar {
  constructor(spec, passengerWeightKg) {
    this.spec = spec;
    this.weight = passengerWeightKg;
    this.position = spec.initialFloor;
    this.speed = 0;
    this.leg = null;
    this.phase = Phase.IDLE;
    this.phaseEnd = 0;
    this.stops = [];               // { floor, dir, board: [Passenger], alight: [Passenger] }
    this.passengers = [];          // on board
    this.floorsTravelled = 0;
    this.stopsMade = 0;
    this._leftBehind = [];         // refused at the open stop
  }

  get direction() {
    return travelDirection(this.position, this.stops);
  }

  nextFloor() {
    const motion = this.phase === Phase.MOVING && this.leg ? this.leg.dir : 0;
    return nextStoppableFloor(this.position, this.speed, motion, this.spec.acceleration);
  }

  /** What an allocation method may see of this car (the `alloc` message fields). */
  state() {
    return {
      id: this.spec.id, position: this.position, nextFloor: this.nextFloor(),
      direction: this.direction, load: this.passengers.length,
      stops: this.stops.map((s) => ({ floor: s.floor, dir: s.dir, on: s.board.length, off: s.alight.length })),
    };
  }

  canBoard() {
    const n = this.passengers.length + 1;
    return n <= this.spec.maxPersons && n * this.weight <= this.spec.maxWeightKg + EPS;
  }

  /** Insert the passenger's two stops; planned stops are never removed or reordered.
   *  Returns the events of a passenger who joins the stop whose doors are open. */
  assign(p, now, ins = null) {
    const { src, dst } = p.request, dir = dst > src ? 1 : -1;
    ins ??= planInsertion(this.stops, this.direction, this.nextFloor(), src, dst);
    if (ins.joinOn) this.stops[ins.iOn].board.push(p);
    else this.stops.splice(ins.iOn, 0, { floor: src, dir, board: [p], alight: [] });
    if (ins.joinOff) this.stops[ins.iOff].alight.push(p);
    else this.stops.splice(ins.iOff, 0, { floor: dst, dir, board: [], alight: [p] });
    const events = [];
    if (ins.iOn === 0 && ins.joinOn && this.phase === Phase.OPEN) {
      this.phaseEnd += this._board(this.stops[0], now, events);
    }
    return events;
  }

  /** Run the car from nowS to nowS + dtS: { events, refused }. Event times are exact
   *  and do not depend on dtS. */
  advance(dtS, nowS) {
    const end = nowS + dtS, events = [], refused = [];
    let t = nowS;
    for (;;) {
      if (this.phase === Phase.IDLE) {
        if (!this.stops.length) break;
        const head = this.stops[0];
        if (Math.abs(head.floor - this.position) <= EPS) {
          this.position = head.floor;
          if (!head.alight.length && !this.canBoard()) {
            // full-load bypass: nobody leaves and nobody fits, so the doors stay closed
            for (const p of [...head.board]) {
              p.refusedS = t;
              refused.push(p);
              this._dropPlan(p);
            }
            this.stops.shift();
            continue;
          }
          this.phase = Phase.OPENING;
          this.phaseEnd = t + this.spec.doorOpenS;
        } else {
          this.leg = new Leg(t, this.position, 0, head.floor, this.spec.maxSpeed, this.spec.acceleration);
          this.phase = Phase.MOVING;
        }
      } else if (this.phase === Phase.MOVING) {
        if (this.stops[0].floor !== this.leg.target) this._retarget(t, this.stops[0].floor);
        if (this.leg.end > end + EPS) {
          [this.position, this.speed] = this.leg.at(end);
          break;
        }
        t = this.leg.end;
        this.floorsTravelled += Math.abs(this.leg.target - this.leg.x0);
        this.position = this.leg.target;
        this.speed = 0;
        this.leg = null;
        this.phase = Phase.IDLE;
      } else if (this.phaseEnd > end + EPS) {
        break;
      } else {
        t = this.phaseEnd;
        if (this.phase === Phase.OPENING) {
          this.stopsMade++;
          const dwell = this._serve(this.stops[0], t, events);
          this.phase = Phase.OPEN;
          this.phaseEnd = t + dwell;
        } else if (this.phase === Phase.OPEN) {
          this.stops.shift();
          this.phase = Phase.CLOSING;
          this.phaseEnd = t + this.spec.doorCloseS;
        } else {                                          // CLOSING
          this.phase = Phase.IDLE;
          for (const p of this._leftBehind) p.refusedS = t;   // callers press again now
          refused.push(...this._leftBehind);
          this._leftBehind = [];
        }
      }
    }
    return { events, refused };
  }

  _retarget(t, floor) {
    const [x, v] = this.leg.at(t);
    const braking = v * v / (2 * this.spec.acceleration);
    if ((floor - x) * this.leg.dir + 1e-6 < braking) return;  // cannot stop there any more
    this.floorsTravelled += Math.abs(x - this.leg.x0);
    this.leg = new Leg(t, x, v, floor, this.spec.maxSpeed, this.spec.acceleration);
  }

  /** Doors fully open: passengers leave, then board. Returns the dwell time. */
  _serve(stop, t, events) {
    let dwell = 0;
    for (const p of stop.alight) {
      this.passengers.splice(this.passengers.indexOf(p), 1);
      p.arrivalS = t;
      dwell += p.leaveS;
      events.push(this._event(t, 'DROPOFF', p, stop.floor));
    }
    stop.alight = [];
    return dwell + this._board(stop, t, events);
  }

  _board(stop, t, events) {
    let dwell = 0;
    for (const p of stop.board) {
      if (this.canBoard()) {
        this.passengers.push(p);
        p.pickupS = t;
        dwell += p.boardS;
        events.push(this._event(t, 'PICKUP', p, stop.floor));
      } else {
        this._leftBehind.push(p);      // presses again when the doors have closed
        this._dropPlan(p);
      }
    }
    stop.board = [];
    return dwell;
  }

  _event(timeS, kind, p, floor) {
    return { timeS, kind, request: p.request, elevatorId: this.spec.id, floor };
  }

  /** A refused passenger no longer rides: remove the drop-off (and the stop if empty). */
  _dropPlan(p) {
    const i = this.stops.findIndex((s) => s.alight.includes(p));
    if (i < 0) return;
    const s = this.stops[i];
    s.alight.splice(s.alight.indexOf(p), 1);
    if (i > 0 && !s.alight.length && !s.board.length) this.stops.splice(i, 1);
  }
}

export class SimulationEngine {
  /** @param allocator any method of allocation.js / weighted.js for the same building */
  constructor(building, allocator, { dtS = 0.1, passengerWeightKg = 75 } = {}) {
    this.building = building;
    this.allocator = allocator;
    this.dtS = dtS;
    this.cars = building.elevators.map((s) => new ElevatorCar(s, passengerWeightKg));
    this._carById = new Map(this.cars.map((c) => [c.spec.id, c]));
    this.stepIndex = 0;
    this.passengers = [];
    this.retries = [];             // [request id, retried request id]
    this.rejected = [];
    this.openPassengers = 0;       // assigned and not yet arrived
    this._queue = [];              // { request, draws, root } by call time, then arrival order
    this._entry = new Map();       // request id -> queue entry, while the passenger is open
    this._retryCount = new Map();  // root request id -> retries so far
    this._listeners = [];
  }

  get clockS() {
    return this.stepIndex * this.dtS;
  }

  /** @param listener function(event), event = { timeS, kind, request, elevatorId, floor }
   *  @returns a function that removes the listener */
  onEvent(listener) {
    this._listeners.push(listener);
    return () => { this._listeners = this._listeners.filter((l) => l !== listener); };
  }

  /** Use another method or other settings from the next request on. Planned stops and
   *  earlier allocations stay as they are (REQ-21, REQ-29). */
  setAllocator(allocator) {
    this.allocator = allocator;
  }

  /** Add a call, before the run or during it. */
  addRequest(request, draws = [0, 0]) {
    this._push({ request, draws, root: request });
  }

  snapshot() {
    return { timeS: this.clockS, cars: this.cars.map((c) => c.state()) };
  }

  isDone() {
    return !this._queue.length && this.openPassengers === 0;
  }

  step() {
    const now = this.clockS;
    let due = 0;
    while (due < this._queue.length && this._queue[due].request.timeS <= now + EPS) due++;
    // a retry made here is released at the next step, never in a loop
    for (const entry of this._queue.splice(0, due)) this._release(entry, now);
    for (const car of this.cars) {
      const { events, refused } = car.advance(this.dtS, now);
      this._emit(events);
      for (const e of events) {
        if (e.kind === 'DROPOFF') {
          this.openPassengers--;
          this._forget(e.request.id);
        }
      }
      for (const p of refused) this._retry(p);
    }
    this.stepIndex++;
  }

  /** Step until every passenger has arrived; false if maxTimeS came first. */
  run(maxTimeS = Infinity) {
    while (!this.isDone()) {
      if (this.clockS > maxTimeS) return false;
      this.step();
    }
    return true;
  }

  _push(entry) {
    const t = entry.request.timeS, q = this._queue;
    let i = q.length;
    while (i > 0 && q[i - 1].request.timeS > t) i--;       // equal times keep arrival order
    q.splice(i, 0, entry);
  }

  _emit(events) {
    for (const e of events) for (const listener of this._listeners) listener(e);
  }

  _release(entry, now) {
    const { request: r, draws, root } = entry;
    if (!this.building.anyCarServes(r.src, r.dst)) {
      this.rejected.push(r);
      return;
    }
    const state = this.snapshot();
    const id = this.allocator.allocate(r, state);
    const car = this._carById.get(id);
    const p = new Passenger(r, root.timeS, id, car.spec.boardingTime(draws[0]), car.spec.boardingTime(draws[1]));
    this.passengers.push(p);
    this._entry.set(r.id, entry);
    this.openPassengers++;
    this._emit([{ timeS: r.timeS, kind: 'ASSIGN', request: r, elevatorId: id, floor: r.src }]);
    // a method that chooses the stop order plans with the snapshot it decided from
    const ins = this.allocator.planner?.(state.cars.find((c) => c.id === id), r, state);
    this._emit(car.assign(p, now, ins));
  }

  /** Full car: the passenger presses again (doc 05 assumption 2). */
  _retry(p) {
    this.openPassengers--;
    const old = p.request, { draws, root } = this._entry.get(old.id);
    this._entry.delete(old.id);
    const n = (this._retryCount.get(root.id) ?? 0) + 1;
    this._retryCount.set(root.id, n);
    const request = { id: `${root.id}.${n}`, timeS: p.refusedS, src: old.src, dst: old.dst, retryOf: old.id };
    this.retries.push([request.id, old.id]);
    this._push({ request, draws, root });
  }

  _forget(id) {
    const entry = this._entry.get(id);
    this._entry.delete(id);
    this._retryCount.delete(entry.root.id);
  }
}
