"""Experiment (PC only): re-plan a car's whole route on every new request.

`reorder.py` (doc 07 ADR-6) only chose the position of the new request's two stops,
so the stops already planned kept their order. This method instead re-orders every
stop that is not served yet, each time a request is offered to a car:

1. Keep what is fixed: the first stop while the car stands at its floor (its doors
   may be open), the passengers who board there, and the drop-offs of the riders.
2. Take out every waiting passenger whose pickup can still move, and put them back
   one by one, each at its cheapest allowed position (pickup before drop-off, same
   floor and direction joined). Three insertion orders are tried: the current pickup
   order, the new request first, and the oldest call first.
3. One improvement pass: take each waiting passenger out again and re-insert it at
   its best position, if that lowers the cost.

Candidates also include the direction-rule route of `best_insertion` and the best
single insertion of `reorder_bounded`, so the plan is never worse than these by the
estimate. A route is allowed only if the car never moves away from the target floor
of a passenger on board, and (moving car) its first stop is not behind the braking
point. Routes are scored with the doc 05 objective: the sum of the estimated drop-off
times of all the car's passengers (doc 07 "Estimated stop times"); the dispatch cost
is the change of that sum, the same Delta W as `best_insertion` when nothing moves.

The planner needs each passenger's pickup and drop-off, which the ElevatorState sent
to the controller does not hold (it has only counts per stop). The allocator
therefore reads the simulator's cars directly (`attach`). This is why the method is
PC only and not in REGISTRY. Run: `python -m app.elevator_sim.replan config/run.json
--extra data/classmate/run-classmate.json`; it writes `results/evaluation/replan.md`.
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

from .allocation import COST_EPS, REGISTRY, AllocationGateway, BestInsertionAllocator, stop_times
from .engine import CarStop, Phase, SimulationEngine
from .output import MetricsCollector
from .reorder import _sign, candidate_insertions, wrong_way
from .requests import Request, RequestGenerator, boarding_draws
from .route import EPS, Insertion, PlanStop, plan_insertion

NEW = -1                        # key of the request being offered


class RStop(NamedTuple):
    """A planned stop with passenger keys (not counts)."""
    floor: int
    dir: int
    on: tuple
    off: tuple


class View(NamedTuple):
    """What the planner knows about one car."""
    position: float
    next_floor: int
    direction: int
    load: int
    at_rest: bool
    head_fixed: bool
    riders: dict            # direction -> passengers on board
    stops: list             # list[RStop], visiting order
    src: dict               # key -> pickup floor (waiting passengers)
    dst: dict               # key -> target floor (every passenger)
    t_call: dict            # key -> call time


def cost_of(spec, view: View, route: list[RStop], t: float) -> float:
    """Sum of the estimated drop-off times of the route's passengers."""
    times = stop_times(spec, view.position, [PlanStop(q.floor, q.dir, len(q.on), len(q.off)) for q in route], t)
    return sum(len(q.off) * tk for q, tk in zip(route, times))


def peak_load(view: View, route: list[RStop]) -> int:
    load = peak = view.load
    for q in route:
        load += len(q.on) - len(q.off)
        peak = max(peak, load)
    return peak


def allowed(view: View, route: list[RStop]) -> bool:
    """Doors-open head kept first, braking point respected, no rider carried the wrong way."""
    if view.head_fixed:
        head = view.stops[0]
        if not route or (route[0].floor, route[0].dir) != (head.floor, head.dir) \
                or not set(head.on) <= set(route[0].on) or not set(head.off) <= set(route[0].off):
            return False
    if not view.at_rest and route and _sign(route[0].floor - view.next_floor) * view.direction < 0:
        return False
    aboard = dict(view.riders)
    prev = view.position
    for q in route:
        move = _sign(q.floor - prev)
        if move and aboard[-move] > 0:
            return False
        aboard[q.dir] += len(q.on) - len(q.off)
        prev = q.floor
    return True


def apply(route: list[RStop], ins: Insertion, key, src: int, dst: int) -> list[RStop]:
    delta = 1 if dst > src else -1
    new = list(route)
    if ins.join_on:
        q = new[ins.i_on]
        new[ins.i_on] = q._replace(on=q.on + (key,))
    else:
        new.insert(ins.i_on, RStop(src, delta, (key,), ()))
    if ins.join_off:
        q = new[ins.i_off]
        new[ins.i_off] = q._replace(off=q.off + (key,))
    else:
        new.insert(ins.i_off, RStop(dst, delta, (), (key,)))
    return new


def take_out(route: list[RStop], keys: set, head_fixed: bool) -> list[RStop]:
    """The route without these waiting passengers; empty stops go, twins merge."""
    out: list[RStop] = []
    for i, q in enumerate(route):
        on = tuple(k for k in q.on if k not in keys)
        off = tuple(k for k in q.off if k not in keys)
        if not on and not off and not (i == 0 and head_fixed):
            continue
        if out and (out[-1].floor, out[-1].dir) == (q.floor, q.dir) and not (len(out) == 1 and head_fixed):
            out[-1] = out[-1]._replace(on=out[-1].on + on, off=out[-1].off + off)
        else:
            out.append(RStop(q.floor, q.dir, on, off))
    return out


class Planner:
    def __init__(self, spec, capacity: int, view: View, t: float):
        self.spec, self.cap, self.view, self.t = spec, capacity, view, t

    def score(self, route):
        return (peak_load(self.view, route) > self.cap, cost_of(self.spec, self.view, route, self.t))

    def better(self, a, b) -> bool:
        """Is score a better than b? (feasible first, then cost)"""
        if b is None:
            return True
        if a[0] != b[0]:
            return not a[0]
        return a[1] < b[1] - COST_EPS

    def insert(self, route, key):
        """Best allowed insertion of one passenger, or (None, None)."""
        v = self.view
        best, best_s = None, None
        for ins in candidate_insertions(route, v.src[key], v.dst[key]):
            new = apply(route, ins, key, v.src[key], v.dst[key])
            if not allowed(v, new):
                continue
            s = self.score(new)
            if self.better(s, best_s):
                best, best_s = new, s
        return best, best_s

    def plan(self) -> tuple[list[RStop], tuple]:
        v, old = self.view, self.view.stops
        src, dst = v.src[NEW], v.dst[NEW]
        cands = []
        ins0 = plan_insertion(old, v.direction, v.next_floor, src, dst)      # best_insertion
        r0 = apply(old, ins0, NEW, src, dst)
        if allowed(v, r0):
            cands.append(r0)
        r1, _ = self.insert(old, NEW)                                        # reorder_bounded
        if r1 is not None:
            cands.append(r1)
        movable = list(dict.fromkeys(k for i, q in enumerate(old) for k in q.on
                                     if not (i == 0 and v.head_fixed)))
        base = take_out(old, set(movable), v.head_fixed)
        orders = (movable + [NEW], [NEW] + movable,
                  sorted(movable + [NEW], key=lambda k: (v.t_call[k], k)))
        for order in orders:
            r = base
            for k in order:
                r, _ = self.insert(r, k)
                if r is None:
                    break
            if r is not None:
                cands.append(r)
        if not cands:                                       # cannot happen: append at the end
            n = len(old)
            cands.append(apply(old, Insertion(n, False, n + 1, False), NEW, src, dst))
        best, best_s = None, None
        for r in cands:
            s = self.score(r)
            if self.better(s, best_s):
                best, best_s = r, s
        for k in movable + [NEW]:                            # one improvement pass
            r, s = self.insert(take_out(best, {k}, v.head_fixed), k)
            if r is not None and self.better(s, best_s):
                best, best_s = r, s
        return best, best_s


def car_view(car, request: Request) -> tuple[View, list]:
    """The planner's view of an engine car, and the passenger of every key."""
    people, keys = [], {}

    def key(p):
        if id(p) not in keys:
            keys[id(p)] = len(people)
            people.append(p)
        return keys[id(p)]

    stops = [RStop(s.floor, s.dir, tuple(key(p) for p in s.board), tuple(key(p) for p in s.alight))
             for s in car.stops]
    on_board = {id(p) for p in car.passengers}
    riders = {1: 0, -1: 0}
    src, dst, t_call = {NEW: request.src}, {NEW: request.dst}, {NEW: request.time_s}
    for k, p in enumerate(people):
        dst[k], t_call[k] = p.request.dst, p.request.time_s
        if id(p) in on_board:
            riders[p.request.direction()] += 1
        else:
            src[k] = p.request.src
    pos = car.position
    nxt = car.next_floor()
    at_rest = abs(pos - round(pos)) <= EPS and nxt == round(pos)
    head_fixed = bool(stops) and abs(pos - stops[0].floor) <= EPS
    view = View(pos, nxt, car.direction, len(car.passengers), at_rest, head_fixed, riders,
                stops, src, dst, t_call)
    return view, people


class ReplanAllocator(BestInsertionAllocator):
    """Best Insertion over cars; each car's whole route is re-planned for the offer."""
    NAME = "replan"

    def __init__(self, building, passenger_weight_kg: float):
        super().__init__(building, passenger_weight_kg)
        self.cars: dict = {}
        self._cache: dict = {}
        self.planner = _WholeRoute(self)

    def attach(self, engine: SimulationEngine) -> None:
        self.cars = {c.spec.id: c for c in engine.cars}

    def _plan(self, car, request: Request):
        sig = (car.spec.id, request.request_id, car.position, car.phase,
               tuple((s.floor, s.dir, tuple(map(id, s.board)), tuple(map(id, s.alight))) for s in car.stops))
        if sig not in self._cache:
            if any(k[1] != request.request_id for k in self._cache):
                self._cache.clear()
            view, people = car_view(car, request)
            old_cost = cost_of(car.spec, view, view.stops, request.time_s)
            route, (infeasible, cost) = Planner(car.spec, car.spec.capacity_persons(self.weight),
                                                view, request.time_s).plan()
            self._cache[sig] = (route, people, cost - old_cost - request.time_s, not infeasible)
        return self._cache[sig]

    def evaluate(self, request: Request, car_state) -> tuple[float, bool]:
        _, _, cost, feasible = self._plan(self.cars[car_state.elevator_id], request)
        return cost, feasible


class _WholeRoute:
    """The engine's planner hook: (car, passenger) -> the car's new list of stops."""
    whole_route = True

    def __init__(self, alloc: ReplanAllocator):
        self.alloc = alloc

    def __call__(self, car, p) -> list[CarStop]:
        route, people, _, _ = self.alloc._plan(car, p.request)
        who = lambda k: p if k == NEW else people[k]            # noqa: E731
        return [CarStop(q.floor, q.dir, board=[who(k) for k in q.on], alight=[who(k) for k in q.off])
                for q in route]


# --- experiment runner -----------------------------------------------------------

METHODS = ("best_insertion", "replan")
KEYS = ("total_s", "mean_total_s", "mean_wait_s", "mean_ride_s", "p95_total_s", "max_total_s", "wrong_way")


def run_one(building, rc, requests, seed: int, method: str) -> dict:
    if method == "replan":
        alloc = ReplanAllocator(building, rc.passenger_weight_kg)
        planner = alloc.planner
    else:
        alloc, planner = REGISTRY.get(method, building, rc.passenger_weight_kg), None
    engine = SimulationEngine(building, replace(rc, method=method), AllocationGateway(alloc, building),
                              boarding_draws(requests, seed), planner)
    if planner is not None:
        alloc.attach(engine)
    metrics = MetricsCollector()
    engine.add_listener(metrics)
    t0 = time.perf_counter()
    result = engine.run(requests)
    wall = time.perf_counter() - t0
    m = metrics.summary(result, Path(rc.path).as_posix(), seed, method)["metrics"]
    m["wrong_way"] = wrong_way(result)
    m["wall_s"] = round(wall, 2)
    m["stopped_early"] = result.stopped_early
    return m


def _job(job: tuple) -> list[dict]:
    from .run import RunController
    kind, path, profile, rate, seed = job
    ctl = RunController()
    building, rc = ctl.load(path)
    if kind == "plan":
        building = replace(building, seed=seed)
        reqs = RequestGenerator(building, replace(rc.generator, profile=profile, arrivals_per_minute=rate)).requests()
        scenario = f"{profile} {rate:g}/min"
    else:
        reqs, seed = ctl.requests(), building.seed
        scenario = f"extra: {Path(path).stem}"
    return [{"scenario": scenario, "seed": seed, "method": meth, **run_one(building, rc, reqs, seed, meth)}
            for meth in METHODS]


def main(argv=None) -> int:
    from .batch import LOADS, PROFILES
    ap = argparse.ArgumentParser(prog="elevator_sim.replan", description=__doc__.split("\n\n")[0])
    ap.add_argument("run_file", help="run file of the batch building (config/run.json)")
    ap.add_argument("--seeds", default="1-10")
    ap.add_argument("--profiles", nargs="+", default=list(PROFILES))
    ap.add_argument("--loads", nargs="+", type=float, default=list(LOADS))
    ap.add_argument("--extra", nargs="*", default=[],
                    help="more run files with their own requests_file (e.g. the classmate's building)")
    ap.add_argument("--jobs", type=int, default=None, help="worker processes (default: all cores)")
    ap.add_argument("--out", default="results/evaluation")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    a, _, b = args.seeds.partition("-")
    jobs = [("plan", args.run_file, p, r, s) for p in args.profiles for r in args.loads
            for s in range(int(a), int(b or a) + 1)]
    jobs += [("extra", path, None, None, None) for path in args.extra]
    rows = []
    with ProcessPoolExecutor(args.jobs) as pool:
        for res in pool.map(_job, jobs):
            for m in res:
                print(f"{m['scenario']:28} seed {m['seed']:2} {m['method']:15} W {m['total_s']:>9,.0f}"
                      f" max {m['max_total_s']:6.1f} wrong-way {m['wrong_way']:3}  {m['wall_s']:6.1f} s", flush=True)
            rows += res
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "replan-runs.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    (out / "replan.md").write_text(table(rows) + "\n", encoding="utf-8")
    print(f"wrote {out}/replan.md and replan-runs.json")
    return 0


def table(rows: list[dict]) -> str:
    out = ["# Experiment: whole-route re-planning against the direction rule", "",
           "Generated by `python -m app.elevator_sim.replan` (doc 07 ADR-6). Means over the seeds, in "
           "seconds. \"Wrong way\" counts passengers whose car moved away from their target floor "
           "while they were on board. \"vs BI\" is the change against `best_insertion`. \"wall s\" is "
           "the run time of the simulation.", "",
           "The batch building is `config/run.json` (20 floors, 4 elevators), seeds 1..10 for every "
           "scenario: 4 scenarios x 2 loads x 10 seeds, 80 paired runs per method. The classmate "
           "building row comes from `--extra data/classmate/run-classmate.json` (their parameter file "
           "and request list; [classmate-comparison.md](classmate-comparison.md)). The `reorder_bounded` "
           "and `reorder_free` rows of the same runs are in [reorder.md](reorder.md).", "",
           "| Scenario | Method | W | vs BI | mean | floor wait | ride | p95 | max | max vs BI | wrong way | wall s |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s in dict.fromkeys(r["scenario"] for r in rows):
        base = None
        for meth in METHODS:
            rs = [r for r in rows if r["scenario"] == s and r["method"] == meth]
            mm = {k: sum(r[k] for r in rs) / len(rs) for k in KEYS + ("wall_s",)}
            base = base or mm
            out.append(f"| {s} | `{meth}` | {mm['total_s']:,.0f} | {(mm['total_s'] / base['total_s'] - 1) * 100:+.1f} % |"
                       f" {mm['mean_total_s']:.1f} | {mm['mean_wait_s']:.1f} | {mm['mean_ride_s']:.1f} |"
                       f" {mm['p95_total_s']:.1f} | {mm['max_total_s']:.1f} |"
                       f" {(mm['max_total_s'] / base['max_total_s'] - 1) * 100:+.1f} % | {mm['wrong_way']:.1f} |"
                       f" {mm['wall_s']:.1f} |")
    return "\n".join(out)


if __name__ == "__main__":
    raise SystemExit(main())
