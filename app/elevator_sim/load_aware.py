"""Experiment (PC only): a price for the work a choice leaves to the car.

Delta W (doc 07 "Cost function") counts only the passengers already known. But a car
with a longer route also makes later calls wait. The load-aware cost adds a price:

    Delta W_e(r) + mu * (route time of e with r - route time of e without r)

The route time runs from now until the doors close after the last planned stop.

- `load_m<mu>`: Best Insertion (direction rule) with this cost.
- `replan_l0.005`: whole-route re-planning with the long-wait penalty (`reassign.py`),
  without the price, for comparison.
- `replan_l0.005_m<mu>`: the same with the price; mu then also counts in the choice of
  the stop order.

Every allocation is final (nobody changes car) and no rider goes the wrong way. The
engine and the REGISTRY are unchanged. `--open` runs an extra run file a second time
with every car serving every floor (a what-if: the ranges belong to the building file).

    python -m app.elevator_sim.load_aware config/run.json \\
        --extra data/classmate/run-classmate.json --open data/classmate/run-classmate.json

It writes `results/evaluation/load-aware.md` and `load-aware-runs.json`.
"""
from __future__ import annotations

import argparse
import json
import logging
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from .allocation import REGISTRY, AllocationGateway, BestInsertionAllocator, stop_times
from .config import Building
from .engine import SimulationEngine
from .output import MetricsCollector
from .reassign import PenaltyReplanAllocator, ReassignEngine
from .reorder import wrong_way
from .replan import KEYS
from .requests import RequestGenerator, boarding_draws

LAMBDA = 0.005                  # 1/s, the better value of S17
MUS = (0.5, 1.0)               # s of W per s of route time; from pilots on seeds 11..15 (0.25 to 16 tried)


def route_end(spec, position: float, stops, t: float) -> float:
    """Time the doors close after the last stop of the route (t if it is empty)."""
    if not stops:
        return t
    q = stops[-1]
    return (stop_times(spec, position, stops, t)[-1]
            + spec.door_open_s + spec.boarding_mean_s * (q.on + q.off) + spec.door_close_s)


class LoadAwareAllocator(BestInsertionAllocator):
    """Best Insertion with cost Delta W + mu * increase of the car's route time."""
    NAME = "load_aware"

    def __init__(self, building, passenger_weight_kg: float, mu: float):
        super().__init__(building, passenger_weight_kg)
        self.mu = mu

    def score(self, request, car, spec, old, new, k_on, k_off, pos_in_new) -> float:
        t = request.time_s
        added = route_end(spec, car.position, new, t) - route_end(spec, car.position, old, t)
        return super().score(request, car, spec, old, new, k_on, k_off, pos_in_new) + self.mu * added


def open_ranges(building: Building) -> Building:
    """The same building with every car serving every floor."""
    every = frozenset(building.floors)
    return replace(building, elevators=tuple(replace(e, served_floors=every) for e in building.elevators))


# --- experiment runner -----------------------------------------------------------

def methods_for(mus) -> list[str]:
    return ["best_insertion", *(f"load_m{m:g}" for m in mus), f"replan_l{LAMBDA:g}",
            *(f"replan_l{LAMBDA:g}_m{m:g}" for m in mus)]


def make_engine(building, rc, requests, seed: int, method: str) -> SimulationEngine:
    draws = boarding_draws(requests, seed)
    kind, _, mu = method.partition("_m")
    mu = float(mu or 0.0)
    if kind.startswith("replan_l"):
        lam = float(kind.removeprefix("replan_l"))
        alloc = PenaltyReplanAllocator(building, rc.passenger_weight_kg, lam, mu)
        engine = ReassignEngine(building, replace(rc, method="replan"), AllocationGateway(alloc, building), draws,
                                alloc.planner, reassign=False, free=True, lam=lam)
        alloc.attach(engine)
        return engine
    if kind == "load":
        alloc = LoadAwareAllocator(building, rc.passenger_weight_kg, mu)
    elif method == "best_insertion":
        alloc = REGISTRY.get(method, building, rc.passenger_weight_kg)
    else:
        raise ValueError(f"unknown method {method!r}")
    return SimulationEngine(building, replace(rc, method="best_insertion"),
                            AllocationGateway(alloc, building), draws)


def run_one(building, rc, requests, seed: int, method: str) -> dict:
    engine = make_engine(building, rc, requests, seed, method)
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
        scenario = Path(path).stem.removeprefix("run-") + (", floor ranges" if kind == "extra" else ", all floors")
        if kind == "open":
            building = open_ranges(building)
    return {"scenario": scenario, "seed": seed, "method": method, **run_one(building, rc, reqs, seed, method)}


def _effort(job: tuple) -> tuple:
    """Long runs first, so that all worker processes finish at about the same time."""
    kind, _, profile, rate, _, method = job
    return method.startswith("replan"), rate or 20.0, profile == "inter_floor", kind


def totals(rows: list[dict]) -> list[str]:
    """W summed over the runs of each load, against best_insertion."""
    out = ["| Load | Method | W vs BI | better runs | max vs BI, range over the scenarios |",
           "|---|---|---:|---:|---:|"]
    plan = [r for r in rows if r["scenario"].endswith("/min")]
    for load in dict.fromkeys(r["scenario"].split()[1] for r in plan):
        mine = [r for r in plan if r["scenario"].split()[1] == load]
        base = {(r["scenario"], r["seed"]): r for r in mine if r["method"] == "best_insertion"}
        for meth in dict.fromkeys(r["method"] for r in mine):
            rs = [r for r in mine if r["method"] == meth]
            w = sum(r["total_s"] for r in rs) / sum(b["total_s"] for b in base.values()) - 1
            better = sum(r["total_s"] < base[r["scenario"], r["seed"]]["total_s"] for r in rs)
            ratio = [sum(r["max_total_s"] for r in rs if r["scenario"] == s)
                     / sum(b["max_total_s"] for k, b in base.items() if k[0] == s) - 1
                     for s in dict.fromkeys(r["scenario"] for r in rs)]
            out.append(f"| {load} | `{meth}` | {w * 100:+.1f} % | {better}/{len(rs)} |"
                       f" {min(ratio) * 100:+.0f} % to {max(ratio) * 100:+.0f} % |")
    return out


def table(rows: list[dict], seeds: str) -> str:
    out = ["# Experiment: load-aware cost, stop order and floor ranges", "",
           f"Generated by `python -m app.elevator_sim.load_aware` (doc 07 ADR-6). Seeds {seeds} for every scenario "
           "and load on `config/run.json`; means over the seeds, in seconds. The classmate building is one run "
           "with 2 elevators.", "",
           "- `load_m<mu>`: Best Insertion with cost Delta W + mu x (increase of the car's remaining route time).",
           f"- `replan_l{LAMBDA:g}`: whole-route re-planning with the long-wait penalty of [reassign.md](reassign.md).",
           f"- `replan_l{LAMBDA:g}_m<mu>`: the two together.", "",
           "W never includes the price or the penalty. No passenger changes car. \"vs BI\" is the change against "
           "`best_insertion`. \"Better\" counts the runs with a lower W than `best_insertion`. \"Wrong way\" counts "
           "passengers whose car moved away from their target floor while they were on board. \"wall s\" is the run "
           "time of the simulation.", "",
           "\"All floors\" is a what-if: the same building and requests, but both cars serve every floor. It is not "
           "a comparison with the classmate's result, which was made with the floor ranges.", "",
           "## Summary by load", "", *totals(rows), "", "## All scenarios", "",
           "| Scenario | Method | W | vs BI | better | floor wait | ride | p95 | max | max vs BI | wrong way | wall s |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s in dict.fromkeys(r["scenario"] for r in rows):
        base, base_w = None, {}
        for meth in dict.fromkeys(r["method"] for r in rows):
            rs = [r for r in rows if r["scenario"] == s and r["method"] == meth]
            if not rs:
                continue
            mm = {k: sum(r[k] for r in rs) / len(rs) for k in KEYS + ("wall_s",)}
            if base is None:
                base, base_w = mm, {r["seed"]: r["total_s"] for r in rs}
            better = sum(r["total_s"] < base_w[r["seed"]] for r in rs)
            out.append(f"| {s} | `{meth}` | {mm['total_s']:,.0f} | {(mm['total_s'] / base['total_s'] - 1) * 100:+.1f} % |"
                       f" {better}/{len(rs)} | {mm['mean_wait_s']:.1f} | {mm['mean_ride_s']:.1f} |"
                       f" {mm['p95_total_s']:.1f} | {mm['max_total_s']:.1f} |"
                       f" {(mm['max_total_s'] / base['max_total_s'] - 1) * 100:+.1f} % | {mm['wrong_way']:.1f} |"
                       f" {mm['wall_s']:.1f} |")
    return "\n".join(out)


def main(argv=None) -> int:
    from .batch import LOADS, PROFILES
    ap = argparse.ArgumentParser(prog="elevator_sim.load_aware", description=__doc__.split("\n\n")[0])
    ap.add_argument("run_file", help="run file of the batch building (config/run.json)")
    ap.add_argument("--seeds", default="1-10")
    ap.add_argument("--profiles", nargs="*", default=list(PROFILES))
    ap.add_argument("--loads", nargs="+", type=float, default=list(LOADS))
    ap.add_argument("--mus", nargs="+", type=float, default=list(MUS))
    ap.add_argument("--methods", nargs="+", default=None, help="default: all methods for --mus")
    ap.add_argument("--extra", nargs="*", default=[], help="more run files with their own requests_file")
    ap.add_argument("--open", nargs="*", default=[], help="the same, with every car serving every floor")
    ap.add_argument("--jobs", type=int, default=None, help="worker processes (default: all cores)")
    ap.add_argument("--out", default="results/evaluation")
    ap.add_argument("--name", default="load-aware", help="name of the two output files")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    a, _, b = args.seeds.partition("-")
    methods = args.methods or methods_for(args.mus)
    if methods[0] != "best_insertion":
        methods.insert(0, "best_insertion")     # every table compares with it
    jobs = [("plan", args.run_file, p, r, s, m) for p in args.profiles for r in args.loads
            for s in range(int(a), int(b or a) + 1) for m in methods]
    jobs += [(kind, path, None, None, None, m) for kind, paths in (("extra", args.extra), ("open", args.open))
             for path in paths for m in methods]
    rows = []
    with ProcessPoolExecutor(args.jobs) as pool:
        futures = {j: pool.submit(_job, j) for j in sorted(jobs, key=_effort, reverse=True)}
        for m in (futures[j].result() for j in jobs):       # rows stay in the order of the plan
            print(f"{m['scenario']:28} seed {m['seed']:2} {m['method']:19} W {m['total_s']:>9,.0f}"
                  f" max {m['max_total_s']:6.1f} wrong-way {m['wrong_way']:3} {m['wall_s']:6.1f} s", flush=True)
            rows.append(m)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.name}-runs.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    (out / f"{args.name}.md").write_text(table(rows, args.seeds) + "\n", encoding="utf-8")
    print(f"wrote {out}/{args.name}.md and {args.name}-runs.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
