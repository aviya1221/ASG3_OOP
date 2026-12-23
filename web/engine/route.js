// Route model shared by the cars and every allocation method: a port of
// app/elevator_sim/route.py, function by function (docs/07 "Route model").
// A stop is { floor, dir, on, off }; a route is a list of stops in visiting order.
import { pyRound } from './pymath.js';

export const EPS = 1e-9;

/** d of doc 07: toward the first stop, or that stop's direction at its floor. */
export function travelDirection(position, stops) {
  if (!stops.length) return 0;
  const head = stops[0];
  if (Math.abs(head.floor - position) > EPS) return head.floor > position ? 1 : -1;
  return head.dir;
}

/** g of doc 07: the nearest floor, in the direction of motion, where the car can still stop. */
export function nextStoppableFloor(position, speed, direction, accel) {
  if (speed <= EPS || direction === 0) return pyRound(position);
  const stopAt = position + direction * speed * speed / (2 * accel);
  return (direction > 0 ? Math.ceil(stopAt - 1e-6) : Math.floor(stopAt + 1e-6)) + 0;
}

/** End indexes [a, b] of sweep 1 and sweep 2. */
export function splitSweeps(stops, d) {
  let a = 0;
  while (a < stops.length && stops[a].dir === d) {
    if (a > 0 && (stops[a].floor - stops[a - 1].floor) * d < 0) return [a, a];
    a++;
  }
  let b = a;
  while (b < stops.length && stops[b].dir === -d) b++;
  return [a, b];
}

/** Position of `floor` in stops lo..hi-1, sorted in travel order of `direction`: [index, join]. */
function place(stopAt, lo, hi, floor, direction) {
  for (let i = lo; i < hi; i++) {
    const f = stopAt(i).floor;
    if (f === floor) return [i, true];
    if ((f - floor) * direction > 0) return [i, false];
  }
  return [hi, false];
}

/** Direction rule: where request (src, dst) goes. An insertion is
 *  { iOn, joinOn, iOff, joinOff }; iOff counts in the list after the pickup step. */
export function planInsertion(stops, d, g, src, dst) {
  const delta = dst > src ? 1 : -1, n = stops.length;
  if (!n || d === 0) return { iOn: n, joinOn: false, iOff: n + 1, joinOff: false };
  const [a, b] = splitSweeps(stops, d);
  let lo, hi;
  if (delta !== d) [lo, hi] = [a, b];                      // sweep 2
  else if ((src - g) * d >= 0) [lo, hi] = [0, a];          // sweep 1
  else [lo, hi] = [b, n];                                  // sweep 3
  const [iOn, joinOn] = place((i) => stops[i], lo, hi, src, delta);
  const shifted = (i) => (joinOn || i < iOn ? stops[i] : stops[i - 1]);
  const [iOff, joinOff] = place(shifted, iOn + 1, hi + (joinOn ? 0 : 1), dst, delta);
  return { iOn, joinOn, iOff, joinOff };
}

/** New route with the request added; posInNew[k] is the new index of old stop k. */
export function applyInsertion(stops, ins, src, dst) {
  const delta = dst > src ? 1 : -1;
  const route = stops.map((s) => ({ floor: s.floor, dir: s.dir, on: s.on, off: s.off }));
  const origin = stops.map((_, i) => i);
  if (ins.joinOn) route[ins.iOn].on++;
  else {
    route.splice(ins.iOn, 0, { floor: src, dir: delta, on: 1, off: 0 });
    origin.splice(ins.iOn, 0, -1);
  }
  if (ins.joinOff) route[ins.iOff].off++;
  else {
    route.splice(ins.iOff, 0, { floor: dst, dir: delta, on: 0, off: 1 });
    origin.splice(ins.iOff, 0, -1);
  }
  const posInNew = new Array(stops.length).fill(0);
  origin.forEach((o, i) => { if (o >= 0) posInNew[o] = i; });
  return { route, kOn: ins.iOn, kOff: ins.iOff, posInNew };
}

const sign = (x) => (x > EPS ? 1 : 0) - (x < -EPS ? 1 : 0);

/** Every (pickup, drop-off) position pair, in the order of Python (ties depend on it). */
export function* candidateInsertions(stops, src, dst) {
  const delta = dst > src ? 1 : -1, n = stops.length;
  const same = (q, floor) => q !== null && q.floor === floor && q.dir === delta;
  for (let iOn = 0; iOn <= n; iOn++) {
    let joinOn;
    if (iOn < n && same(stops[iOn], src)) joinOn = true;
    else if (!(iOn > 0 && same(stops[iOn - 1], src))) joinOn = false;
    else continue;
    const after = joinOn ? stops : [...stops.slice(0, iOn), null, ...stops.slice(iOn)];
    const m = after.length;
    for (let iOff = iOn + 1; iOff <= m; iOff++) {
      if (iOff < m && same(after[iOff], dst)) yield { iOn, joinOn, iOff, joinOff: true };
      else if (!same(after[iOff - 1], dst)) yield { iOn, joinOn, iOff, joinOff: false };
    }
  }
}

/** Can the car drive `route` from where it is? (Python: route_ok with mode "free") */
export function routeOk(car, old, route, ins) {
  if (old.length && Math.abs(car.position - old[0].floor) <= EPS && ins.iOn === 0 && !ins.joinOn) {
    return false;                  // the car is at its first stop (doors may be open): keep it first
  }
  const nearest = pyRound(car.position);
  const atRest = Math.abs(car.position - nearest) <= EPS && car.nextFloor === nearest;
  // moving: the first stop must still be ahead of the braking point
  return atRest || !old.length || sign(route[0].floor - car.nextFloor) * car.direction >= 0;
}

/** Passenger-floors ridden away from the target floor if `car` drives `stops`. */
export function wrongWayFloors(car, stops) {
  let up = 0, down = 0;            // passengers on board by direction
  for (const q of car.stops) {
    if (q.dir === 1) up += q.off - q.on; else down += q.off - q.on;
  }
  let total = 0, prev = car.position;
  for (const q of stops) {
    const move = q.floor - prev;
    total += Math.abs(move) * (move > 0 ? down : up);
    if (q.dir === 1) up += q.on - q.off; else down += q.on - q.off;
    prev = q.floor;
  }
  return total;
}
