"""Experiment (PC only): Best Insertion with a free choice of insertion positions.

The proposed method (`best_insertion`) places a request's pickup and drop-off at the
one position the direction rule allows (doc 05 constraint 7, doc 07 route model).
This module tries every position in a car's route instead, keeps the cheapest by
the same cost Delta W, and lets the car drive that order. Stops already planned
keep their relative order, so nothing promised is removed (insert-only).

Two variants mark the two ends of the trade-off found in the classmate comparison
(doc 07 ADR-6, results/evaluation/classmate-comparison.md):

- `reorder_bounded`: a car never moves away from the target floor of a passenger
  on board. Waiting passengers may be picked up in any order, and an empty car may
  turn around.
- `reorder_free`: no direction limit at all (only "pickup before drop-off").

The methods are not in REGISTRY on purpose: the ESP32 firmware, the parity check
and the optimality-gap search stay on the three methods of doc 07. They run only
through this module (`python -m app.elevator_sim.reorder ...`), which also writes
`results/evaluation/reorder.md`.
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from dataclasses import replace
from pathlib import Path

from .allocation import COST_EPS, AllocationGateway, BestInsertionAllocator, REGISTRY
from .config import Building, ElevatorSpec
from .engine import SimulationEngine
from .output import MetricsCollector
from .requests import CsvRequestReader, Request, RequestGenerator, boarding_draws
from .route import EPS, Insertion, PlanStop, apply_insertion, plan_insertion
from .state import ElevatorState

MODES = ("bounded", "free")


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


def route_ok(car: ElevatorState, old: list[PlanStop], new: list[PlanStop], ins: Insertion,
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


def max_load(car: ElevatorState, route: list[PlanStop]) -> int:
    load = peak = car.load
    for q in route:
        load += q.on - q.off
        peak = max(peak, load)
    return peak


class ReorderAllocator(BestInsertionAllocator):
    """Best Insertion over all positions allowed by `mode`; the same planner drives the car."""

    def __init__(self, building: Building, passenger_weight_kg: float, mode: str = "bounded"):
        super().__init__(building, passenger_weight_kg)
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        self.mode = mode
        self.NAME = f"reorder_{mode}"

    def best(self, request: Request, car: ElevatorState) -> tuple[Insertion, float, bool]:
        """Cheapest insertion: (insertion, cost, capacity feasible). The direction-rule
        insertion is tried first, so ties keep the behaviour of `best_insertion`. Every
        candidate is checked, that one too: on a route that was already reordered the
        sweep rule of route.py can give a position that breaks `mode`. Appending both
        stops at the end is always allowed, so some candidate passes."""
        spec = self.building.spec(car.elevator_id)
        cap = spec.capacity_persons(self.weight)
        old = list(car.stops)
        first = plan_insertion(old, car.direction, car.next_floor, request.src, request.dst)
        best = None
        for ins in [first, *candidate_insertions(old, request.src, request.dst)]:
            new, k_on, k_off, pos = apply_insertion(old, ins, request.src, request.dst)
            if not route_ok(car, old, new, ins, self.mode):
                continue
            cost = self.cost_parts(request, car, spec, old, new, k_off, pos)
            key = (max_load(car, new) <= cap, cost)
            if best is None or (key[0] and not best[2]) or \
                    (key[0] == best[2] and cost < best[1] - COST_EPS):
                best = (ins, cost, key[0])
        return best

    def evaluate(self, request: Request, car: ElevatorState) -> tuple[float, bool]:
        _, cost, feasible = self.best(request, car)
        return cost, feasible

    def planner(self, state: ElevatorState, request: Request) -> Insertion:
        return self.best(request, state)[0]


# --- experiment runner -----------------------------------------------------------

def _run(building: Building, rc, requests, seed: int, method: str) -> tuple[dict, list]:
    if method in REGISTRY.names():
        alloc, planner = REGISTRY.get(method, building, rc.passenger_weight_kg), None
    else:
        alloc = ReorderAllocator(building, rc.passenger_weight_kg, method.removeprefix("reorder_"))
        planner = alloc.planner
    engine = SimulationEngine(building, replace(rc, method=method), AllocationGateway(alloc, building),
                              boarding_draws(requests, seed), planner)
    metrics = MetricsCollector()
    engine.add_listener(metrics)
    t0 = time.perf_counter()
    result = engine.run(requests)
    wall = time.perf_counter() - t0
    m = metrics.summary(result, Path(rc.path).as_posix(), seed, method)["metrics"]
    m["wrong_way"] = wrong_way(result)
    m["wall_s"] = round(wall, 2)
    m["stopped_early"] = result.stopped_early
    return m, result.passengers


def wrong_way(result) -> int:
    """Passengers whose car moved away from their target floor while they were on board."""
    # rebuilt from the passengers' own times: the car's floor at every stop event
    stops = {}
    for p in result.passengers:
        if p.pickup_s is not None:
            stops.setdefault(p.elevator_id, set()).add((round(p.pickup_s, 6), p.request.src))
        if p.arrival_s is not None:
            stops.setdefault(p.elevator_id, set()).add((round(p.arrival_s, 6), p.request.dst))
    order = {e: sorted(s) for e, s in stops.items()}
    n = 0
    for p in result.passengers:
        if p.pickup_s is None or p.arrival_s is None:
            continue
        d = p.request.direction()
        path = [f for t, f in order[p.elevator_id] if p.pickup_s - 1e-6 <= t <= p.arrival_s + 1e-6]
        if any((b - a) * d < 0 for a, b in zip(path, path[1:])):
            n += 1
    return n


METHODS = ("best_insertion", "reorder_bounded", "reorder_free")
KEYS = ("total_s", "mean_total_s", "mean_wait_s", "mean_ride_s", "p95_total_s", "max_total_s", "wrong_way")


def main(argv=None) -> int:
    from .batch import LOADS, PROFILES
    from .run import RunController
    ap = argparse.ArgumentParser(prog="elevator_sim.reorder", description=__doc__.split("\n\n")[0])
    ap.add_argument("run_file", help="run file of the batch building (config/run.json)")
    ap.add_argument("--seeds", default="1-10")
    ap.add_argument("--profiles", nargs="+", default=list(PROFILES))
    ap.add_argument("--loads", nargs="+", type=float, default=list(LOADS))
    ap.add_argument("--extra", nargs="*", default=[],
                    help="more run files with their own requests_file (e.g. the classmate's building)")
    ap.add_argument("--out", default="results/evaluation")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    a, _, b = args.seeds.partition("-")
    seeds = range(int(a), int(b or a) + 1)
    rows = []
    building, rc = RunController().load(args.run_file)
    for profile in args.profiles:
        for rate in args.loads:
            for seed in seeds:
                bs = replace(building, seed=seed)
                reqs = RequestGenerator(bs, replace(rc.generator, profile=profile, arrivals_per_minute=rate)).requests()
                for method in METHODS:
                    m, _ = _run(bs, rc, reqs, seed, method)
                    rows.append({"scenario": f"{profile} {rate:g}/min", "seed": seed, "method": method, **m})
                    print(f"{profile:12} {rate:4g} seed {seed:2} {method:16} W {m['total_s']:>9,.0f}"
                          f" max {m['max_total_s']:6.1f} wrong-way {m['wrong_way']:3}  {m['wall_s']:6.1f} s", flush=True)
    for path in args.extra:
        ctl = RunController()
        eb, erc = ctl.load(path)
        reqs = ctl.requests()
        for method in METHODS:
            m, _ = _run(eb, erc, reqs, eb.seed, method)
            rows.append({"scenario": f"extra: {Path(path).stem}", "seed": eb.seed, "method": method, **m})
            print(f"{Path(path).stem:12} {method:16} W {m['total_s']:>9,.0f} max {m['max_total_s']:6.1f}"
                  f" wrong-way {m['wrong_way']:3}", flush=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "reorder-runs.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    (out / "reorder.md").write_text(table(rows) + "\n", encoding="utf-8")
    print(f"wrote {out}/reorder.md and reorder-runs.json")
    return 0


def table(rows: list[dict]) -> str:
    out = ["# Experiment: stop order with and without the direction rule", "",
           "Generated by `python -m app.elevator_sim.reorder` (doc 07 ADR-6). Means over the seeds, in "
           "seconds. \"Wrong way\" counts passengers whose car moved away from their target floor "
           "while they were on board. \"vs BI\" is the change of W against `best_insertion`.", "",
           "| Scenario | Method | W | vs BI | mean | floor wait | ride | p95 | max | wrong way |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    scen = list(dict.fromkeys(r["scenario"] for r in rows))
    for s in scen:
        base = None
        for meth in METHODS:
            rs = [r for r in rows if r["scenario"] == s and r["method"] == meth]
            mm = {k: sum(r[k] for r in rs) / len(rs) for k in KEYS}
            base = mm["total_s"] if base is None else base
            out.append(f"| {s} | `{meth}` | {mm['total_s']:,.0f} | {(mm['total_s'] - base) / base * 100:+.1f} % |"
                       f" {mm['mean_total_s']:.1f} | {mm['mean_wait_s']:.1f} | {mm['mean_ride_s']:.1f} |"
                       f" {mm['p95_total_s']:.1f} | {mm['max_total_s']:.1f} | {mm['wrong_way']:.1f} |")
    return "\n".join(out)


if __name__ == "__main__":
    raise SystemExit(main())
