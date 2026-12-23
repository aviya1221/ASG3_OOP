"""Optimality gap (doc 07 "Evaluation Plan", item 5): on small cases, the distance of each
allocation method from the best possible allocation.

A case is the first N requests of profile `mixed` for seed s, served by the first 3 cars
of the building. Every one of the 3^N assignments of requests to cars is fixed in advance
and simulated with the same engine, route model, time step and boarding draws as the
methods; the lowest total waiting time is W*. The gap of a method is (W - W*) / W*.

    python -m app.elevator_sim.gap config/run.json                  # N = 10, seeds 1..10
    python -m app.elevator_sim.gap config/run.json --seeds 1 --n 6  # quick check
    python -m app.elevator_sim.gap config/run.json --reuse-optimum  # methods only, W* from the last file

The optimum does not depend on the methods. `--reuse-optimum` takes it from
`optimality-gap.json` after checking that the case is the same and that its optimal
assignment still gives W*.

The fixed assignments use the direction rule for the stop order. `weighted` with detours
also chooses the stop order, so its gap can be negative.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import time
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

from .allocation import REGISTRY, AllocationGateway, Allocator
from .batch import METHODS
from .config import Building, RunConfig
from .engine import SimulationEngine
from .requests import Request, RequestGenerator, boarding_draws

CARS = 3


def _root(request_id: str) -> str:
    return request_id.split(".")[0]


class FixedAllocator(Allocator):
    """Reads the car of each request from a plan fixed in advance (`request_id` root -> car);
    a retry keeps the car of its original request."""

    NAME = "fixed"

    def __init__(self, plan: dict[str, str]):
        self.plan = plan

    def allocate(self, request, state):
        return self.plan[_root(request.request_id)]


class Recording(Allocator):
    """Wraps a method and records the first car it gives each request."""

    def __init__(self, inner: Allocator):
        self.inner, self.NAME, self.chosen = inner, inner.NAME, {}
        self.planner = getattr(inner, "planner", None)

    def allocate(self, request, state):
        car = self.inner.allocate(request, state)
        self.chosen.setdefault(_root(request.request_id), car)
        return car


def case(building: Building, rc: RunConfig, seed: int, n: int):
    """The small case of one seed: (building with 3 cars, first n requests, boarding draws)."""
    b = replace(building, seed=seed)
    b = replace(b, elevators=b.elevators[:CARS])
    gen = RequestGenerator(b, replace(rc.generator, profile="mixed"))
    requests = gen.requests()[:n]
    return b, requests, boarding_draws(requests, seed)


def total_wait(b: Building, rc: RunConfig, requests: list[Request], draws,
               allocator: Allocator) -> float | None:
    """W of one run; None if a passenger never arrives."""
    engine = SimulationEngine(b, rc, AllocationGateway(allocator, b), draws,
                              getattr(allocator, "planner", None))
    result = engine.run(requests)
    done = [p for p in result.passengers if p.arrival_s is not None]
    if len(done) < len(requests):
        return None
    return sum(p.waiting_time() for p in done)


# --- worker state (one copy per process) ----------------------------------------
_W: dict = {}


def _init(b, rc, requests, draws):
    _W.update(b=b, rc=rc, requests=requests, draws=draws,
              ids=[r.request_id for r in requests])


def _eval(combo: tuple[str, ...]):
    w = total_wait(_W["b"], _W["rc"], _W["requests"], _W["draws"],
                   FixedAllocator(dict(zip(_W["ids"], combo))))
    return w, combo


def gap_for_seed(building: Building, rc: RunConfig, seed: int, n: int, pool_size=None,
                 names=METHODS, known: dict | None = None) -> dict:
    b, requests, draws = case(building, rc, seed, n)
    cars = [e.id for e in b.elevators]
    methods = {}
    for name in names:
        rec = Recording(REGISTRY.get(name, b, rc.passenger_weight_kg, rc.weighted))
        w = total_wait(b, replace(rc, method=name), requests, draws, rec)
        methods[name] = {"W": w, "assignment": [rec.chosen.get(r.request_id) for r in requests]}
    listed = [[r.request_id, r.time_s, r.src, r.dst] for r in requests]
    if known is not None:
        w = total_wait(b, rc, requests, draws,
                       FixedAllocator(dict(zip([r.request_id for r in requests], known["optimal_assignment"]))))
        if known["requests"] != listed or known["cars"] != cars or w is None \
                or abs(w - known["W_star"]) > 1e-6:
            raise ValueError(f"seed {seed}: the stored optimum is not from this case; run without --reuse-optimum")
        for m in methods.values():
            m["gap_pct"] = (m["W"] - w) / w * 100 if m["W"] is not None else None
        return {**known, "methods": methods}
    t0 = time.perf_counter()
    best_w, best, n_best, failed = float("inf"), None, 0, 0
    with Pool(pool_size, initializer=_init, initargs=(b, rc, requests, draws)) as pool:
        for w, combo in pool.imap_unordered(_eval, itertools.product(cars, repeat=n),
                                            chunksize=256):
            if w is None:
                failed += 1
            elif w < best_w - 1e-9:
                best_w, best, n_best = w, combo, 1
            elif abs(w - best_w) <= 1e-9:
                n_best += 1
                best = min(best, combo)          # deterministic among ties
    for m in methods.values():
        m["gap_pct"] = (m["W"] - best_w) / best_w * 100 if m["W"] is not None else None
    return {"seed": seed, "requests": listed,
            "cars": cars, "assignments": len(cars) ** n, "unfinished": failed,
            "W_star": best_w, "optimal_assignment": list(best), "optimal_count": n_best,
            "methods": methods, "search_s": round(time.perf_counter() - t0, 1)}


def report(results: list[dict], n: int, dt: float) -> str:
    names = list(results[0]["methods"])
    out = ["# Evaluation: optimality gap", "",
           "Generated by `python -m app.elevator_sim.gap` (doc 07 Evaluation Plan, item 5). "
           f"Each case: the first {n} requests of profile `mixed` for the seed, the first {CARS} cars "
           f"of `config/simulation.json`, time step {dt:g} s. W* is the lowest total waiting time "
           f"over all {CARS}^{n} = {CARS ** n:,} assignments fixed in advance, simulated with the "
           "same engine, route model and boarding draws as the methods. "
           "Gap = (W - W*) / W*. Times in seconds.", "",
           "The fixed assignments use the direction rule for the stop order. `weighted` with detours "
           "also chooses the stop order, so W* is not a lower limit for it and its gap can be negative.", "",
           "| Seed | W* | " + " | ".join(f"`{m}` W | gap" for m in names) + " |",
           "|---|---|" + "---|---|" * len(names)]
    for r in results:
        cells = []
        for m in names:
            mm = r["methods"][m]
            cells.append(f"{mm['W']:,.1f} | {mm['gap_pct']:.1f} %")
        out.append(f"| {r['seed']} | {r['W_star']:,.1f} | " + " | ".join(cells) + " |")

    def mean(xs):
        return sum(xs) / len(xs)
    out.append("| **mean** | {:,.1f} | ".format(mean([r["W_star"] for r in results])) + " | ".join(
        f"{mean([r['methods'][m]['W'] for r in results]):,.1f} | "
        f"**{mean([r['methods'][m]['gap_pct'] for r in results]):.1f} %**" for m in names) + " |")
    out += ["", "| Method | mean gap | max gap | seeds at W* (gap < 0.05 %) |", "|---|---|---|---|"]
    for m in names:
        g = [r["methods"][m]["gap_pct"] for r in results]
        out.append(f"| `{m}` | {mean(g):.1f} % | {max(g):.1f} % | {sum(x < 0.05 for x in g)}/{len(g)} |")
    unfinished = sum(r["unfinished"] for r in results)
    out += ["", f"Assignments in which a passenger never arrived: {unfinished}. "
            "Search time per seed: " + ", ".join(f"{r['search_s']:.0f} s" for r in results) + ".", ""]
    return "\n".join(out)


def _seeds(text: str) -> range:
    a, _, b = text.partition("-")
    return range(int(a), int(b or a) + 1)


def main(argv=None) -> int:
    from .run import RunController
    p = argparse.ArgumentParser(prog="elevator_sim.gap", description=__doc__.split("\n\n")[0])
    p.add_argument("run_file")
    p.add_argument("--seeds", default="1-10")
    p.add_argument("--n", type=int, default=10, help="requests per case")
    p.add_argument("--methods", nargs="+", default=list(METHODS), choices=REGISTRY.names())
    p.add_argument("--reuse-optimum", action="store_true", help="take W* from the last result file")
    p.add_argument("--out", default="results/evaluation")
    args = p.parse_args(argv)
    building, rc = RunController().load(args.run_file)
    known = {}
    if args.reuse_optimum:
        old = json.loads((Path(args.out) / "optimality-gap.json").read_text(encoding="utf-8"))
        known = {r["seed"]: r for r in old["results"]}
        missing = [s for s in _seeds(args.seeds) if s not in known]
        if old["n"] != args.n or missing:
            p.error(f"no stored optimum for n = {args.n}, seeds {missing or args.seeds}")
    results = []
    t0 = time.perf_counter()
    for seed in _seeds(args.seeds):
        r = gap_for_seed(building, rc, seed, args.n, names=args.methods, known=known.get(seed))
        results.append(r)
        print(f"seed {seed:2}: W* {r['W_star']:8.1f}  " + "  ".join(
            f"{m} {v['W']:8.1f} ({v['gap_pct']:+.1f} %)" for m, v in r["methods"].items())
            + f"  [{r['search_s']:.0f} s, {os.cpu_count()} cores]", flush=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "optimality-gap.json").write_text(json.dumps(
        {"run_config": Path(args.run_file).as_posix(), "n": args.n, "results": results},
        indent=1) + "\n", encoding="utf-8")
    (out / "optimality-gap.md").write_text(report(results, args.n, rc.dt_s) + "\n", encoding="utf-8")
    print(f"done in {time.perf_counter() - t0:.0f} s; wrote {out}/optimality-gap.md and .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
