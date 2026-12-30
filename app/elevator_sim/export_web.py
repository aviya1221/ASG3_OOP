"""Parity cases for the browser engine (NFR-10, TC-053): runs this simulator and writes
everything `web/test/parity.test.js` needs to repeat each run in JavaScript and compare
it: building, requests, boarding draws, method settings and the expected events.
File format: doc 08 "Parity Case Files".

    python -m app.elevator_sim.export_web                  # the committed cases, web/test/parity/
    python -m app.elevator_sim.export_web --sweep DIR      # a wide sweep into DIR (not committed);
                                                           # then, with PARITY_DIR set to DIR:
    node --test "web/test/*.test.js"
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

from .allocation import BASELINE_METHODS, REGISTRY, AllocationGateway
from .config import REPO_ROOT, Building, ConfigLoader, GeneratorConfig, LinkConfig, RunConfig
from .engine import SimulationEngine
from .requests import CsvRequestReader, Request, RequestGenerator, boarding_draws
from .weighted import PRESETS

OUT_DIR = REPO_ROOT / "web" / "test" / "parity"
TOWER = "config/simulation.json"            # 20 floors, 4 cars
CLASSMATE = "data/classmate/config.json"    # basements, cars that skip floors, unequal cars
DT_S, WEIGHT_KG = 0.1, 75.0


class _Events:
    def __init__(self):
        self.rows = []

    def on_event(self, e):
        self.rows.append([e.time_s, e.kind, e.request.request_id, e.elevator_id, e.floor])

    def on_step(self, state):
        pass


def _load(path: str, seed: int, max_persons: int | None) -> tuple[dict, Building]:
    """The contract config with the case's changes, as JSON data and as a Building."""
    config = json.loads((REPO_ROOT / path).read_text(encoding="utf-8"))
    config["seed"] = seed
    building = replace(ConfigLoader.load_building(REPO_ROOT / path), seed=seed)
    if max_persons is not None:
        for e in config["building"]["elevators"]:
            e["max_persons"] = max_persons
        building = replace(building, elevators=tuple(
            replace(e, max_persons=max_persons) for e in building.elevators))
    return config, building


def make_case(name: str, path: str, method: str, preset: str | None = None, profile: str = "mixed",
              rate: float = 10.0, minutes: float = 15.0, seed: int = 1, max_persons: int | None = None,
              requests: list[Request] | None = None, change: tuple[float, str] | None = None) -> dict:
    """Run one case. `change` = (time, preset): the settings of `weighted` from that time on."""
    config, building = _load(path, seed, max_persons)
    generator = GeneratorConfig(0.0, minutes * 60.0, profile, rate, 0.85)
    if requests is None:
        requests = RequestGenerator(building, generator).requests()
    draws = boarding_draws(requests, seed)
    rc = RunConfig(path=name, simulation_config=path, requests_file=None, generator=generator,
                   dt_s=DT_S, passenger_weight_kg=WEIGHT_KG, method=method,
                   link=LinkConfig(False, "wifi", 1000, 3), output_dir="results")

    def allocator(preset_name):
        return REGISTRY.get(method, building, WEIGHT_KG, PRESETS[preset_name] if preset_name else None)

    def settings(preset_name):
        return {"preset": preset_name, **asdict(PRESETS[preset_name])} if preset_name else None

    first = allocator(preset)
    engine = SimulationEngine(building, rc, AllocationGateway(first, building), draws,
                              getattr(first, "planner", None))
    events = _Events()
    engine.add_listener(events)
    if change:
        plain_step, second = engine.step, allocator(change[1])

        def step():
            if engine.clock_s >= change[0]:
                engine.gateway.target = second
                for car in engine.cars:
                    car.planner = second.planner
            plain_step()
        engine.step = step
    result = engine.run(requests)
    if result.stopped_early:
        raise RuntimeError(f"{name}: the run did not finish")
    return {
        "format": 1, "name": name, "simulation_config": config,
        "time_step_s": DT_S, "passenger_weight_kg": WEIGHT_KG,
        "method": method, "settings": settings(preset),
        "change": {"time_s": change[0], "settings": settings(change[1])} if change else None,
        "requests": [[r.request_id, r.time_s, r.src, r.dst, *draws[r.request_id]] for r in requests],
        "events": events.rows,
        "retries": [list(pair) for pair in result.retries],
    }


def committed_cases() -> list[dict]:
    cases = [make_case(f"weighted-{p}-{profile}", TOWER, "weighted", p, profile, rate)
             for p in PRESETS for profile, rate in (("mixed", 10.0), ("up_peak", 20.0))]
    cases += [make_case(f"{m}-down_peak", TOWER, m, profile="down_peak", rate=20.0)
              for m in BASELINE_METHODS]
    # full cars: 3 persons per car, so passengers are refused and press again
    cases += [make_case(f"{m}-full_car", TOWER, m, profile="up_peak", rate=20.0, minutes=8.0,
                        max_persons=3) for m in BASELINE_METHODS]
    cases.append(make_case("weighted-balanced-full_car", TOWER, "weighted", "balanced", "up_peak",
                           20.0, minutes=8.0, max_persons=3))
    cases.append(make_case("weighted-change-during-run", TOWER, "weighted", "balanced", "inter_floor",
                           20.0, change=(450.0, "smooth_ride")))
    building = ConfigLoader.load_building(REPO_ROOT / CLASSMATE)
    listed = CsvRequestReader(REPO_ROOT / "data/classmate/requests.csv", building).requests()
    cases += [make_case(f"weighted-{p}-classmate", CLASSMATE, "weighted", p, seed=building.seed,
                        requests=listed) for p in ("balanced", "classic")]
    return cases


def sweep_plan(seeds=(1,)) -> list[dict]:
    """`make_case` arguments: every method and preset x profile x load x seed, both buildings."""
    methods = [(m, None) for m in BASELINE_METHODS] + [("weighted", p) for p in PRESETS]
    return [dict(name=f"{tag}-{method}-{preset}-{profile}-{rate:.0f}-{seed}", path=path, method=method,
                 preset=preset, profile=profile, rate=rate, minutes=10.0, seed=seed)
            for path, tag, loads in ((TOWER, "tower", (10.0, 20.0)), (CLASSMATE, "classmate", (5.0, 10.0)))
            for method, preset in methods
            for profile in ("up_peak", "mixed", "down_peak", "inter_floor")
            for rate in loads for seed in seeds]


def write_case(case: dict, out_dir: Path) -> Path:
    path = out_dir / f"{case['name']}.json"
    path.write_text(json.dumps(case, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    return path


def _counts(case: dict) -> tuple[int, int]:
    return sum(1 for e in case["events"] if e[1] == "ASSIGN"), len(case["retries"])


def _sweep_one(plan: dict, out_dir: Path) -> tuple[int, int]:
    case = make_case(**plan)
    write_case(case, out_dir)
    return _counts(case)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="elevator_sim.export_web", description=__doc__.splitlines()[0])
    parser.add_argument("--sweep", metavar="DIR", help="write the wide sweep into DIR instead")
    parser.add_argument("--only", metavar="TEXT", default="", help="only sweep cases with TEXT in the name")
    parser.add_argument("--jobs", type=int, default=4, help="processes of the sweep (default 4)")
    args = parser.parse_args(argv)
    out_dir = Path(args.sweep) if args.sweep else OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.sweep:
        plans = [plan for plan in sweep_plan() if args.only in plan["name"]]
        with ProcessPoolExecutor(args.jobs) as pool:
            counts = list(pool.map(_sweep_one, plans, [out_dir] * len(plans)))
    else:
        cases = committed_cases()
        for case in cases:
            write_case(case, out_dir)
        counts = [_counts(case) for case in cases]
    allocations, retries = (sum(column) for column in zip(*counts))
    print(f"wrote {len(counts)} cases to {out_dir}: {allocations} allocations, {retries} retries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
