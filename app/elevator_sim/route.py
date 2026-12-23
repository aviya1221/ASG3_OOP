"""Route model shared by the simulator's cars and every allocation method.

Doc 07 "Route model": a car's planned stops are visited in three sweeps,
(1) stops in the current direction d at or beyond the next stoppable floor g,
(2) stops of the opposite direction, (3) stops in direction d behind g, each in
travel order. A car keeps its stops as one list in visiting order (the order sent
to the ESP32), so the sweeps are recovered from the list: sweep 1 is the leading
run of stops with direction d, sweep 2 the following run with -d, sweep 3 the rest.

A stop is identified by (floor, direction). Passengers going the same way to or
from the same floor share one stop (doc 07, "join"). Insertion never removes or
reorders existing stops (doc 05, insert-only sigma_e).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

EPS = 1e-9


@dataclass(frozen=True)
class Insertion:
    """Where a request goes in a route of length n.

    The pickup goes at index `i_on` (joining the stop there if `join_on`, else a
    new stop is inserted before it). `i_off` is an index in the list *after* the
    pickup step.
    """
    i_on: int
    join_on: bool
    i_off: int
    join_off: bool


def travel_direction(position: float, stops) -> int:
    """d of doc 07: toward the first stop, or that stop's direction at its floor."""
    if not stops:
        return 0
    head = stops[0]
    if abs(head.floor - position) > EPS:
        return 1 if head.floor > position else -1
    return head.dir


def next_stoppable_floor(position: float, speed: float, direction: int, accel: float) -> int:
    """g of doc 07: the nearest floor, in the direction of motion, where the car can still stop."""
    if speed <= EPS or direction == 0:
        return round(position)
    stop_at = position + direction * speed * speed / (2.0 * accel)
    return math.ceil(stop_at - 1e-6) if direction > 0 else math.floor(stop_at + 1e-6)


def split_sweeps(stops, d: int) -> tuple[int, int]:
    """End indexes of sweep 1 and sweep 2: stops[:a] is sweep 1, stops[a:b] sweep 2.

    If sweep 2 is empty, sweeps 1 and 3 have the same direction and follow each
    other; sweep 1 then ends where the travel order breaks (sweep 3 lies behind g,
    sweep 1 at or beyond it, so the first floor of sweep 3 is behind the last of sweep 1).
    """
    a = 0
    while a < len(stops) and stops[a].dir == d:
        if a > 0 and (stops[a].floor - stops[a - 1].floor) * d < 0:
            return a, a
        a += 1
    b = a
    while b < len(stops) and stops[b].dir == -d:
        b += 1
    return a, b


def _place(stops, lo: int, hi: int, floor: int, direction: int) -> tuple[int, bool]:
    """Position of `floor` in stops[lo:hi], sorted in travel order of `direction`."""
    for i in range(lo, hi):
        f = stops[i].floor
        if f == floor:
            return i, True
        if (f - floor) * direction > 0:
            return i, False
    return hi, False


def plan_insertion(stops, d: int, g: int, src: int, dst: int) -> Insertion:
    """Find the pickup and drop-off positions of request (src, dst) in a route.

    `stops` items need `.floor` and `.dir`. The pickup goes into the first sweep
    whose direction is the request's and that still reaches src; the drop-off goes
    into the same sweep after it (a passenger never rides the wrong way).
    """
    delta = 1 if dst > src else -1
    if not stops or d == 0:
        n = len(stops)          # idle car: the request alone (stops is empty)
        return Insertion(n, False, n + 1, False)
    a, b = split_sweeps(stops, d)
    if delta == d:
        if (src - g) * d >= 0:
            lo, hi = 0, a                       # sweep 1
        else:
            lo, hi = b, len(stops)              # sweep 3
    else:
        lo, hi = a, b                           # sweep 2
    i_on, join_on = _place(stops, lo, hi, src, delta)
    shift = 0 if join_on else 1
    hi_after = hi + shift
    start = i_on + 1
    i_off, join_off = _place(_Shifted(stops, i_on, join_on), start, hi_after, dst, delta)
    return Insertion(i_on, join_on, i_off, join_off)


class _Shifted:
    """Read-only view of `stops` after the pickup step (for the drop-off search)."""

    def __init__(self, stops, i_on: int, join_on: bool):
        self.stops, self.i_on, self.join_on = stops, i_on, join_on

    def __getitem__(self, i):
        if self.join_on or i < self.i_on:
            return self.stops[i]
        if i == self.i_on:
            raise IndexError("the new pickup stop is never searched")
        return self.stops[i - 1]


@dataclass
class PlanStop:
    """A stop of the allocator's view: [floor, dir, on, off] (protocol v2)."""
    floor: int
    dir: int
    on: int
    off: int


def apply_insertion(stops: list[PlanStop], ins: Insertion, src: int, dst: int
                    ) -> tuple[list[PlanStop], int, int, list[int]]:
    """New route with the request added; returns (route, k_on, k_off, pos_in_new)."""
    delta = 1 if dst > src else -1
    new = [PlanStop(s.floor, s.dir, s.on, s.off) for s in stops]
    origin = list(range(len(stops)))            # origin[i] = old index or -1
    if ins.join_on:
        new[ins.i_on].on += 1
    else:
        new.insert(ins.i_on, PlanStop(src, delta, 1, 0))
        origin.insert(ins.i_on, -1)
    if ins.join_off:
        new[ins.i_off].off += 1
    else:
        new.insert(ins.i_off, PlanStop(dst, delta, 0, 1))
        origin.insert(ins.i_off, -1)
    pos_in_new = [0] * len(stops)
    for i, o in enumerate(origin):
        if o >= 0:
            pos_in_new[o] = i
    return new, ins.i_on, ins.i_off, pos_in_new


# --- free insertion positions (reorder.py, weighted.py) ---------------------------

def _sign(x: float) -> int:
    return (x > EPS) - (x < -EPS)


def candidate_insertions(stops, src: int, dst: int):
    """Every (pickup, drop-off) position pair, pickup first; joins a stop with the
    same floor and direction instead of adding a twin next to it."""
    delta = 1 if dst > src else -1
    n = len(stops)

    def same(q, floor):
        return q.floor == floor and q.dir == delta

    for i_on in range(n + 1):
        on_opts = []
        if i_on < n and same(stops[i_on], src):
            on_opts.append(True)
        elif not (i_on > 0 and same(stops[i_on - 1], src)):
            on_opts.append(False)
        for join_on in on_opts:
            after = list(stops) if join_on else list(stops[:i_on]) + [None] + list(stops[i_on:])
            m = len(after)
            for i_off in range(i_on + 1, m + 1):
                if i_off < m and after[i_off] is not None and same(after[i_off], dst):
                    yield Insertion(i_on, join_on, i_off, True)
                elif not (after[i_off - 1] is not None and same(after[i_off - 1], dst)):
                    yield Insertion(i_on, join_on, i_off, False)


def route_ok(car, old: list[PlanStop], new: list[PlanStop], ins: Insertion,
             mode: str) -> bool:
    """Can the car drive `new`, and (bounded) does nobody on board ride the wrong way?"""
    if old and abs(car.position - old[0].floor) <= EPS and ins.i_on == 0 and not ins.join_on:
        return False            # the car is at its first stop (doors may be open): keep it first
    at_rest = abs(car.position - round(car.position)) <= EPS and car.next_floor == round(car.position)
    if not at_rest and old and _sign(new[0].floor - car.next_floor) * car.direction < 0:
        return False            # moving: the first stop must still be ahead of the braking point
    if mode == "free":
        return True
    aboard = {1: 0, -1: 0}      # passengers on board by direction (stop dir = passenger dir)
    for q in old:
        aboard[q.dir] += q.off - q.on
    prev = car.position
    for q in new:
        move = _sign(q.floor - prev)
        if move and aboard[-move] > 0:
            return False
        aboard[q.dir] += q.on - q.off
        prev = q.floor
    return True


def wrong_way_floors(car, stops) -> float:
    """Passenger-floors ridden away from the target floor if `car` drives `stops`."""
    aboard = {1: 0, -1: 0}      # passengers on board by direction (stop dir = passenger dir)
    for q in car.stops:
        aboard[q.dir] += q.off - q.on
    total, prev = 0.0, car.position
    for q in stops:
        move = q.floor - prev
        total += abs(move) * aboard[-1 if move > 0 else 1]
        aboard[q.dir] += q.on - q.off
        prev = q.floor
    return total
