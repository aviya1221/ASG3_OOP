"""Experiment (PC only): reassign waiting passengers, and a long-wait penalty.

Two ways to lower W without carrying a passenger away from the target floor
(doc 07 ADR-6), each alone and both together:

(a) `reassign`: Best Insertion chooses the car of a new request as usual. Then every
    waiting passenger is offered again to all cars with the direction rule, and moves
    only if the sum of the estimated drop-off times (doc 05) goes down. A passenger
    stays with the car once it brakes for their floor or stands there.
(b) `replan_l<lambda>`: whole-route re-planning (`replan.py`), but a route is scored by
    the sum of the estimated drop-off times + lambda * the sum of (floor wait)^2, so a
    passenger who has waited long is expensive to move back again.
(a+b) `both_l<lambda>`: (b) for the new request, then (a) with the score of (b) and
    every insertion position that carries no rider the wrong way.

A moving car can lose the stop it is heading for. If the rest of its route is then
empty or behind it, it brakes to the next floor it can stop at, keeps its doors closed,
and goes on from there (`ReassignCar`).

The engine and the REGISTRY are unchanged. Run: `python -m app.elevator_sim.reassign
config/run.json --extra data/classmate/run-classmate.json`; it writes
`results/evaluation/reassign.md`.
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

from .allocation import COST_EPS, REGISTRY, AllocationGateway
from .engine import CarStop, ElevatorCar, Leg, Passenger, Phase, SimulationEngine
from .output import MetricsCollector
from .reorder import wrong_way
from .replan import (KEYS, NEW, Planner, ReplanAllocator, RStop, View, allowed, apply, car_view, peak_load,
                     take_out)
from .requests import Request, RequestGenerator, boarding_draws
from .route import EPS, plan_insertion, travel_direction

LAMBDAS = (0.005, 0.02)                 # 1/s: weight of the squared floor waits
MAX_PASSES = 5                          # of the reassignment search per request


def score_route(spec, view: View, route: list[RStop], t: float, lam: float, mu: float = 0.0) -> float:
    """Sum of the estimated drop-off times + lam * sum of (pickup - call)^2
    + mu * the time the route ends (`load_aware.py`; 0 in this experiment)."""
    clock, dwell, prev, total, late = t, 0.0, view.position, 0.0, 0.0
    doors = spec.door_open_s + spec.door_close_s
    for floor, _, on, off in route:             # the times of `allocation.stop_times`, in one loop
        clock += dwell + _travel_time(spec, prev, floor)
        total += len(off) * clock
        if lam:
            for k in on:
                late += (clock - view.t_call[k]) ** 2
        dwell = doors + spec.boarding_mean_s * (len(on) + len(off))
        prev = floor
    return total + lam * late + mu * (clock + dwell)


@lru_cache(maxsize=100_000)
def _travel_time(spec, a: float, b: int) -> float:
    return spec.travel_time(a, b)


class PenaltyPlanner(Planner):
    """The route search of `replan.py` with the long-wait penalty in the score."""

    def __init__(self, spec, capacity: int, view: View, t: float, lam: float, mu: float = 0.0):
        super().__init__(spec, capacity, view, t)
        self.lam, self.mu = lam, mu

    def score(self, route):
        return (peak_load(self.view, route) > self.cap,
                score_route(self.spec, self.view, route, self.t, self.lam, self.mu))


class ReassignCar(ElevatorCar):
    """A car whose next stop can be taken away while it is moving."""
    turning = False                     # braking to the next floor with nothing to serve there

    def set_stops(self, stops: list[CarStop], now: float) -> None:
        self.stops = stops
        if self.phase == Phase.MOVING:
            self.turning = not self._head_ahead()
            if self.turning and self.leg.target != self.next_floor():
                self._retarget(now, self.next_floor())

    def _head_ahead(self) -> bool:
        return bool(self.stops) and (self.stops[0].floor - self.next_floor()) * self.leg.dir >= 0

    def advance(self, dt_s: float, now_s: float):
        if self.turning and self._head_ahead():     # a new stop ahead: drive on
            self.turning = False
        if self.turning:
            end = now_s + dt_s
            if self.leg.end > end + EPS:
                self.position, self.speed = self.leg.at(end)
                return [], []
            t = self.leg.end
            self.floors_travelled += abs(self.leg.target - self.leg.x0)
            self.position, self.speed = float(self.leg.target), 0.0
            self.leg, self.phase, self.turning = None, Phase.IDLE, False
            return super().advance(end - t, t)
        return super().advance(dt_s, now_s)

    def committed(self) -> bool:
        """The car stands at its first stop, or already brakes for it."""
        if not self.stops:
            return False
        dist = abs(self.stops[0].floor - self.position)
        if dist <= EPS:
            return True
        return (self.phase == Phase.MOVING and self.leg.target == self.stops[0].floor
                and self.speed ** 2 / (2.0 * self.spec.acceleration) >= dist - 1e-6)

    def start(self, route: list, now: float) -> tuple[float, int, bool, float]:
        """(position, next floor, at rest, time) from which `route` is driven. If a moving
        car must turn first, it starts at rest from the floor where it can stop."""
        nxt = self.next_floor()
        if self.phase == Phase.MOVING and not (route and (route[0].floor - nxt) * self.leg.dir >= 0):
            x, v = self.leg.at(now)
            return float(nxt), nxt, True, Leg(now, x, v, nxt, self.spec.max_speed, self.spec.acceleration).end
        return self.position, nxt, self.phase != Phase.MOVING, now


class PenaltyReplanAllocator(ReplanAllocator):
    """`replan` with the long-wait penalty (b)."""
    NAME = "replan_penalty"

    def __init__(self, building, passenger_weight_kg: float, lam: float, mu: float = 0.0):
        super().__init__(building, passenger_weight_kg)
        self.lam, self.mu = lam, mu
        self.engine = None

    def attach(self, engine) -> None:
        super().attach(engine)
        self.engine = engine

    def _plan(self, car, request: Request):
        sig = (car.spec.id, request.request_id, car.position, car.phase,
               tuple((s.floor, s.dir, tuple(map(id, s.board)), tuple(map(id, s.alight))) for s in car.stops))
        if sig not in self._cache:
            if any(k[1] != request.request_id for k in self._cache):
                self._cache.clear()
            view, people = car_view(car, request)
            now = self.engine.clock_s
            pos, nxt, rest, t = car.start(view.stops, now)
            # a retry has waited since the first call of its chain
            calls = {k: p.original_call_s for k, p in enumerate(people)}
            calls[NEW] = self.engine._root.get(request.request_id, request).time_s
            view = view._replace(position=pos, next_floor=nxt, at_rest=rest, t_call=calls,
                                 direction=travel_direction(pos, view.stops),
                                 head_fixed=bool(view.stops) and car.phase != Phase.MOVING
                                 and abs(pos - view.stops[0].floor) <= EPS)
            old = score_route(car.spec, view, view.stops, t, self.lam, self.mu)
            route, (infeasible, cost) = PenaltyPlanner(car.spec, car.spec.capacity_persons(self.weight),
                                                       view, t, self.lam, self.mu).plan()
            self._cache[sig] = (route, people, cost - old - request.time_s, not infeasible)
        return self._cache[sig]


class ReassignEngine(SimulationEngine):
    """The engine plus (a): after every new request, waiting passengers may change car.

    `reassign=False` only swaps in `ReassignCar`, which then behaves like `ElevatorCar`.
    `free=False` inserts with the direction rule, `free=True` at every allowed position."""

    def __init__(self, building, config, gateway, boarding, planner=None,
                 reassign: bool = True, free: bool = False, lam: float = 0.0):
        super().__init__(building, config, gateway, boarding, planner)
        self.cars = [ReassignCar(s, config.passenger_weight_kg, planner) for s in building.elevators]
        self._car_by_id = {c.spec.id: c for c in self.cars}
        self._alone = {s.id: replace(building, elevators=(s,)) for s in building.elevators}
        self.reassign, self.free, self.lam = reassign, free, lam
        self.moves = 0                  # passengers who changed car

    def _release(self, r: Request, now: float) -> None:
        super()._release(r, now)
        if self.reassign:
            self._memo = {}
            for _ in range(MAX_PASSES):
                if not self._improve(now):
                    break

    # --- one reassignment pass --------------------------------------------------
    def _route(self, car) -> list[RStop]:
        return [RStop(s.floor, s.dir, tuple(map(id, s.board)), tuple(map(id, s.alight))) for s in car.stops]

    def _view(self, car, route, now: float) -> tuple[View, float]:
        pos, nxt, rest, t = car.start(route, now)
        riders = {1: 0, -1: 0}
        for p in car.passengers:
            riders[p.request.direction()] += 1
        fixed = bool(route) and car.phase != Phase.MOVING and abs(pos - route[0].floor) <= EPS
        view = View(pos, nxt, travel_direction(pos, route), len(car.passengers), rest, fixed, riders,
                    route, self._src, self._dst, self._call)
        return view, t

    def _insert(self, car, route, k, now: float):
        """(route with passenger k, score change), or (None, inf) if k cannot join.
        Kept for the later passes of the same request, while the car's route is the same."""
        sig = (car.spec.id, k, len(car.passengers), car.phase_end, tuple(route))
        if sig not in self._memo:
            self._memo[sig] = self._best_insert(car, route, k, now)
        return self._memo[sig]

    def _best_insert(self, car, route, k, now: float):
        view, t = self._view(car, route, now)
        src, dst = self._src[k], self._dst[k]
        cap = car.spec.capacity_persons(self.config.passenger_weight_kg)
        if self.free:
            new, _ = PenaltyPlanner(car.spec, cap, view, t, self.lam).insert(route, k)
        else:
            new = apply(route, plan_insertion(route, view.direction, view.next_floor, src, dst), k, src, dst)
            if not allowed(view, new):
                new = None
        if new is None or peak_load(view, new) > cap:
            return None, float("inf")
        return new, (score_route(car.spec, view, new, t, self.lam)
                     - score_route(car.spec, view, route, t, self.lam))

    def _improve(self, now: float) -> bool:
        """Offer every movable waiting passenger to all cars, oldest call first."""
        waiting = []
        for car in self.cars:
            for i, s in enumerate(car.stops):
                if not (i == 0 and car.committed()):
                    waiting += [(p.original_call_s, len(waiting), p) for p in s.board]
        everyone = [p for c in self.cars for s in c.stops for p in s.board + s.alight]
        self._src = {id(p): p.request.src for p in everyone}
        self._dst = {id(p): p.request.dst for p in everyone}
        self._call = {id(p): p.original_call_s for p in everyone}
        self._who = {id(p): p for p in everyone}
        moved = False
        for _, _, p in sorted(waiting, key=lambda w: w[:2]):
            if p.pickup_s is None:      # may have boarded an open car during this pass
                moved |= self._offer(p, now)
        return moved

    def _offer(self, p: Passenger, now: float) -> bool:
        k, home = id(p), self._car_by_id[p.elevator_id]
        full = self._route(home)
        view, t = self._view(home, full, now)
        rest = take_out(full, {k}, view.head_fixed)
        rest_view, rest_t = self._view(home, rest, now)
        gain = (score_route(home.spec, view, full, t, self.lam)
                - score_route(home.spec, rest_view, rest, rest_t, self.lam))
        best, best_cost, best_car = None, gain - COST_EPS, None
        for car in self.cars:
            if car is home or not self._alone[car.spec.id].any_car_serves(p.request.src, p.request.dst):
                continue
            new, cost = self._insert(car, self._route(car), k, now)
            if new is not None and cost < best_cost:
                best, best_cost, best_car = new, cost, car
        if best is None:
            return False
        self._apply(home, rest, now)
        root = self._root.get(p.request.request_id, p.request)
        z_board, z_leave = self.boarding[root.request_id]
        p.elevator_id = best_car.spec.id
        p.board_s, p.leave_s = best_car.spec.boarding_time(z_board), best_car.spec.boarding_time(z_leave)
        self._apply(best_car, best, now)
        self.moves += 1
        return True

    def _apply(self, car, route, now: float) -> None:
        car.set_stops([CarStop(q.floor, q.dir, [self._who[k] for k in q.on], [self._who[k] for k in q.off])
                       for q in route], now)
        if car.phase == Phase.OPEN and car.stops[0].board:      # doors open: board at once
            events, refused, dwell = car._board(car.stops[0], now)
            car.phase_end += dwell
            self._emit(events)
            self._retry(refused)


# --- experiment runner -----------------------------------------------------------

METHODS = ("best_insertion", "reassign", *(f"replan_l{x:g}" for x in LAMBDAS), *(f"both_l{x:g}" for x in LAMBDAS))


def make_engine(building, rc, requests, seed: int, method: str) -> SimulationEngine:
    draws = boarding_draws(requests, seed)
    kind, _, lam = method.partition("_l")
    if kind in ("replan", "both"):
        alloc = PenaltyReplanAllocator(building, rc.passenger_weight_kg, float(lam))
        engine = ReassignEngine(building, replace(rc, method="replan"), AllocationGateway(alloc, building), draws,
                                alloc.planner, reassign=kind == "both", free=True, lam=float(lam))
        alloc.attach(engine)
        return engine
    gateway = AllocationGateway(REGISTRY.get("best_insertion", building, rc.passenger_weight_kg), building)
    cls = ReassignEngine if method == "reassign" else SimulationEngine
    return cls(building, replace(rc, method="best_insertion"), gateway, draws)


def run_one(building, rc, requests, seed: int, method: str) -> dict:
    engine = make_engine(building, rc, requests, seed, method)
    metrics = MetricsCollector()
    engine.add_listener(metrics)
    t0 = time.perf_counter()
    result = engine.run(requests)
    wall = time.perf_counter() - t0
    m = metrics.summary(result, Path(rc.path).as_posix(), seed, method)["metrics"]
    m["wrong_way"] = wrong_way(result)
    m["moves"] = getattr(engine, "moves", 0)
    m["wall_s"] = round(wall, 2)
    m["stopped_early"] = result.stopped_early
    return m


def _job(job: tuple) -> dict:
    from .run import RunController
    kind, path, profile, rate, seed, method = job
    ctl = RunController()
    building, rc = ctl.load(path)
    if kind == "plan":
        building = replace(building, seed=seed)
        reqs = RequestGenerator(building, replace(rc.generator, profile=profile, arrivals_per_minute=rate)).requests()
        scenario = f"{profile} {rate:g}/min"
    else:
        reqs, seed = ctl.requests(), building.seed
        scenario = f"extra: {Path(path).stem}"
    return {"scenario": scenario, "seed": seed, "method": method, **run_one(building, rc, reqs, seed, method)}


def table(rows: list[dict]) -> str:
    out = ["# Experiment: reassignment and a long-wait penalty", "",
           "Generated by `python -m app.elevator_sim.reassign` (doc 07 ADR-6). Means over the seeds, in "
           "seconds. The runs are those of [replan.md](replan.md): seeds 1..10 for 4 scenarios x 2 loads on "
           "`config/run.json` (80 paired runs per method), and the classmate building (one run).", "",
           "- `reassign`: Best Insertion, then every waiting passenger is offered again to all cars.",
           "- `replan_l<lambda>`: whole-route re-planning with the penalty lambda x (floor wait)^2.",
           "- `both_l<lambda>`: the two together.", "",
           "W never includes the penalty. \"vs BI\" is the change against `best_insertion`. \"Better\" counts "
           "the seeds with a lower W than `best_insertion`. \"Wrong way\" counts passengers whose car moved "
           "away from their target floor while they were on board. \"Moves\" counts changes of car. "
           "\"wall s\" is the run time of the simulation.", "",
           "| Scenario | Method | W | vs BI | better | floor wait | ride | p95 | max | max vs BI | wrong way | moves | wall s |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s in dict.fromkeys(r["scenario"] for r in rows):
        base, base_w = None, {}
        for meth in dict.fromkeys(r["method"] for r in rows):
            rs = [r for r in rows if r["scenario"] == s and r["method"] == meth]
            if not rs:
                continue
            mm = {k: sum(r[k] for r in rs) / len(rs) for k in KEYS + ("wall_s", "moves")}
            if base is None:
                base, base_w = mm, {r["seed"]: r["total_s"] for r in rs}
            better = sum(r["total_s"] < base_w[r["seed"]] for r in rs)
            out.append(f"| {s} | `{meth}` | {mm['total_s']:,.0f} | {(mm['total_s'] / base['total_s'] - 1) * 100:+.1f} % |"
                       f" {better}/{len(rs)} | {mm['mean_wait_s']:.1f} | {mm['mean_ride_s']:.1f} |"
                       f" {mm['p95_total_s']:.1f} | {mm['max_total_s']:.1f} |"
                       f" {(mm['max_total_s'] / base['max_total_s'] - 1) * 100:+.1f} % | {mm['wrong_way']:.1f} |"
                       f" {mm['moves']:.0f} | {mm['wall_s']:.1f} |")
    return "\n".join(out)


def main(argv=None) -> int:
    from .batch import LOADS, PROFILES
    ap = argparse.ArgumentParser(prog="elevator_sim.reassign", description=__doc__.split("\n\n")[0])
    ap.add_argument("run_file", help="run file of the batch building (config/run.json)")
    ap.add_argument("--seeds", default="1-10")
    ap.add_argument("--profiles", nargs="+", default=list(PROFILES))
    ap.add_argument("--loads", nargs="+", type=float, default=list(LOADS))
    ap.add_argument("--methods", nargs="+", default=list(METHODS), choices=METHODS)
    ap.add_argument("--extra", nargs="*", default=[], help="more run files with their own requests_file")
    ap.add_argument("--jobs", type=int, default=None, help="worker processes (default: all cores)")
    ap.add_argument("--out", default="results/evaluation")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    a, _, b = args.seeds.partition("-")
    jobs = [("plan", args.run_file, p, r, s, m) for p in args.profiles for r in args.loads
            for s in range(int(a), int(b or a) + 1) for m in args.methods]
    jobs += [("extra", path, None, None, None, m) for path in args.extra for m in args.methods]
    rows = []
    with ProcessPoolExecutor(args.jobs) as pool:
        for m in pool.map(_job, jobs):
            print(f"{m['scenario']:28} seed {m['seed']:2} {m['method']:15} W {m['total_s']:>9,.0f}"
                  f" max {m['max_total_s']:6.1f} wrong-way {m['wrong_way']:3} moves {m['moves']:5}"
                  f" {m['wall_s']:6.1f} s", flush=True)
            rows.append(m)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "reassign-runs.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    (out / "reassign.md").write_text(table(rows) + "\n", encoding="utf-8")
    print(f"wrote {out}/reassign.md and reassign-runs.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
