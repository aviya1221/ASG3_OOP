"""Run Controller (EDD-Simulator §2.1): loads the two input files, builds the
request source, the gateway, the engine and the listeners, runs, writes output.

Usage, from the repository root:
    python -m app.elevator_sim config/run.json
    python -m app.elevator_sim config/run.json --method eta --requests-out data/requests/mixed.csv
    python -m app.elevator_sim config/run.json --view --speed 20      # 3D view (EDD-GUI)
"""
from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import replace
from pathlib import Path

from .allocation import REGISTRY, AllocationGateway
from .config import Building, ConfigError, ConfigLoader, RunConfig
from .engine import RunResult, SimulationEngine
from .output import MetricsCollector, OutputWriter
from .requests import CsvRequestReader, Request, RequestGenerator, boarding_draws, write_requests_csv

log = logging.getLogger("elevator_sim")


class RunController:
    def __init__(self):
        self.building: Building | None = None
        self.run_config: RunConfig | None = None
        self.view = None

    def load(self, run_path: str, method: str | None = None) -> tuple[Building, RunConfig]:
        run_config = ConfigLoader.load_run_config(run_path)
        if method:
            run_config = replace(run_config, method=method)
        building = ConfigLoader.load_building(run_config.simulation_config)
        problems = run_config.validate(building, REGISTRY.names())
        if run_config.link.enabled:
            problems.append("esp32.enabled: hardware-in-the-loop mode is not built yet (card S11)")
        if problems:
            raise ConfigError("; ".join(problems))
        self.building, self.run_config = building, run_config
        return building, run_config

    def requests(self) -> list[Request]:
        rc, b = self.run_config, self.building
        if rc.requests_file:
            return CsvRequestReader(rc.requests_file, b).requests()
        return RequestGenerator(b, rc.generator).requests()

    def run(self, run_path: str, method: str | None = None, run_name: str | None = None,
            requests_out: str | None = None, listeners=(), view: bool = False,
            speed: float = 10.0) -> tuple[RunResult, dict, Path, Path]:
        building, rc = self.load(run_path, method)
        requests = self.requests()
        if rc.generator is not None and not requests_out:     # REQ-48, doc 08 "Output"
            requests_out = f"data/requests/{run_name or rc.run_name}.csv"
        if requests_out:
            write_requests_csv(requests_out, requests)
        allocator = REGISTRY.get(rc.method, building, rc.passenger_weight_kg)
        gateway = AllocationGateway(allocator, building)
        engine = SimulationEngine(building, rc, gateway, boarding_draws(requests, building.seed))
        writer = OutputWriter(rc.output_dir, run_name or rc.run_name)
        metrics = MetricsCollector()
        for listener in (writer, metrics, *listeners):
            engine.add_listener(listener)
        if view:                        # imported here: runs without --view need no display
            from .view3d import View3D
            self.view = View3D(building, rc.method, speed)
            self.view.attach(engine)
        result = engine.run(requests)
        summary = metrics.summary(result, Path(run_path).as_posix(), building.seed, rc.method)
        csv_path, summary_path = writer.close(summary)
        return result, summary, csv_path, summary_path

    def run_batch(self, run_path: str, profiles=None, loads=None, seeds=range(1, 11),
                  methods=None) -> list[dict]:
        """Every method on every scenario, load and paired seed (doc 07, TC-019); see batch.py."""
        from .batch import LOADS, PROFILES, run_batch
        building, rc = self.load(run_path)
        return run_batch(building, rc, profiles or PROFILES, loads or LOADS, seeds, methods)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="elevator_sim", description="Run one elevator simulation.")
    parser.add_argument("run_file", help="run file, e.g. config/run.json")
    parser.add_argument("--method", help="override allocator.method of the run file")
    parser.add_argument("--name", help="output name (default: run file name)")
    parser.add_argument("--requests-out", help="also write the request list to this CSV")
    parser.add_argument("--view", action="store_true", help="show the run in the 3D view")
    parser.add_argument("--speed", type=float, default=10.0,
                        help="3D view: simulated seconds per real second (default 10)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    controller = RunController()
    try:
        result, summary, csv_path, summary_path = controller.run(
            args.run_file, args.method, args.name, args.requests_out, view=args.view, speed=args.speed)
    except (ConfigError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    m = summary["metrics"]
    print(f"{summary['allocator']}: {summary['passengers']} passengers, {len(summary['retries'])} retries, "
          f"W = {m['total_s']} s, mean {m['mean_total_s']} s (wait {m['mean_wait_s']}, ride {m['mean_ride_s']}), "
          f"max {m['max_total_s']} s")
    print(f"wrote {csv_path} and {summary_path}")
    view = controller.view
    if view is not None:
        if result.stopped_early and not view.is_open():
            print(f"3D view closed at t = {result.end_time_s:.1f} s: run stopped, output written up to then")
        print(f"3D view: {view.frames} frames, average {view.average_fps():.1f} per second")
        view.finish("finished: close the window")
    return 1 if result.stopped_early else 0
