"""Shared test helpers: fixture buildings, a run-config factory, a one-call engine
runner, a spy allocator and the output oracle of docs/09-STP-STD.md (Approach)."""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from app.elevator_sim.allocation import REGISTRY, AllocationGateway, Allocator
from app.elevator_sim.config import (Building, ConfigLoader, GeneratorConfig, LinkConfig,
                                     RunConfig)
from app.elevator_sim.engine import SimulationEngine
from app.elevator_sim.output import MetricsCollector, OutputWriter
from app.elevator_sim.requests import Request, boarding_draws

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests" / "fixtures"
B1_PATH = FIXTURES / "B1.json"
B2_PATH = FIXTURES / "B2.json"
B20_PATH = REPO / "config" / "simulation.json"


def load(path: Path) -> Building:
    return ConfigLoader.load_building(path)


def with_spec(building: Building, **changes) -> Building:
    """Same building with every car's spec changed (e.g. max_persons=1)."""
    return replace(building, elevators=tuple(replace(e, **changes) for e in building.elevators))


def run_config(sim_path: Path = B2_PATH, method: str = "best_insertion", dt_s: float = 0.1,
               generator: GeneratorConfig | None = None, output_dir: str = "results",
               path: str = "test-run.json") -> RunConfig:
    return RunConfig(path=path, simulation_config=str(sim_path), requests_file=None,
                     generator=generator, dt_s=dt_s, passenger_weight_kg=75.0, method=method,
                     link=LinkConfig(False, "wifi", 1000, 3), output_dir=output_dir)


def reqs(*rows) -> list[Request]:
    """reqs((1, 0.0, 0, 5), ...) -> Requests with IDs 'R1', ..."""
    return [Request(f"R{i}", float(t), int(s), int(d)) for i, t, s, d in rows]


class Spy(Allocator):
    """Wraps an allocator (or forces a choice) and records every call."""

    NAME = "spy"

    def __init__(self, inner: Allocator | None = None, force: dict[str, str] | None = None):
        self.inner, self.force = inner, force or {}
        self.calls: list[tuple[float, Request, object]] = []

    def allocate(self, request, state):
        self.calls.append((state.time_s, request, state))
        if request.request_id in self.force:
            return self.force[request.request_id]
        if self.inner is not None:
            return self.inner.allocate(request, state)
        return state.cars[0].elevator_id


class Recorder:
    """EventListener that keeps events and step snapshots."""

    def __init__(self):
        self.events, self.states = [], []

    def on_event(self, e):
        self.events.append(e)

    def on_step(self, state):
        self.states.append(state)


def simulate(building: Building, requests: list[Request], method: str = "best_insertion",
             dt_s: float = 0.1, allocator: Allocator | None = None, boarding=None,
             listeners=(), max_time_s=None):
    """Run the engine in-process; returns (result, engine, recorder, gateway)."""
    rc = run_config(method=method, dt_s=dt_s)
    target = allocator or REGISTRY.get(method, building, rc.passenger_weight_kg)
    gateway = AllocationGateway(target, building)
    draws = boarding if boarding is not None else boarding_draws(requests, building.seed)
    engine = SimulationEngine(building, rc, gateway, draws)
    rec = Recorder()
    for listener in (rec, *listeners):
        engine.add_listener(listener)
    result = engine.run(requests, max_time_s=max_time_s)
    return result, engine, rec, gateway


def run_to_files(building: Building, requests: list[Request], out_dir: Path, name: str,
                 method: str = "best_insertion"):
    """Simulate and write the output CSV + summary like RunController does."""
    rc = run_config(method=method, output_dir=str(out_dir))
    gateway = AllocationGateway(REGISTRY.get(method, building, 75.0), building)
    engine = SimulationEngine(building, rc, gateway, boarding_draws(requests, building.seed))
    writer, metrics = OutputWriter(out_dir, name), MetricsCollector()
    engine.add_listener(writer)
    engine.add_listener(metrics)
    result = engine.run(requests)
    summary = metrics.summary(result, "test", building.seed, method)
    return result, summary, *writer.close(summary)


# --- output oracle ------------------------------------------------------------
class LoadProbe:
    """EventListener checking every car's load and speed at every step (TC-025, TC-021)."""

    def __init__(self, engine: SimulationEngine, weight_kg: float = 75.0):
        self.engine, self.weight = engine, weight_kg
        self.violations: list[str] = []
        self.max_load = 0

    def on_event(self, e):
        pass

    def on_step(self, state):
        for car in self.engine.cars:
            n = len(car.passengers)
            self.max_load = max(self.max_load, n)
            if n > car.spec.max_persons or n * self.weight > car.spec.max_weight_kg + 1e-9:
                self.violations.append(f"{state.time_s}: {car.spec.id} carries {n}")
            if car.speed > car.spec.max_speed + 1e-9:
                self.violations.append(f"{state.time_s}: {car.spec.id} speed {car.speed}")


def oracle(rows: list[dict], building: Building, retries: dict[str, str] | None = None) -> list[str]:
    """Invariants of the STP output oracle on output-CSV rows. A request whose
    passenger was refused (full car) has ASSIGN only and a linked retry."""
    problems = []
    retried = set((retries or {}).values())
    ids = {e.id for e in building.elevators}
    by_req = defaultdict(list)
    for r in rows:
        by_req[r["request_id"]].append(r)
        if r["elevator_id"] not in ids:
            problems.append(f"{r['request_id']}: unknown elevator {r['elevator_id']}")
    times = [float(r["time_s"]) for r in rows]
    if times != sorted(times):
        problems.append("rows not in time order")
    for rid, rs in by_req.items():
        kinds = [r["event"] for r in rs]
        if rid in retried:
            if kinds != ["ASSIGN"]:
                problems.append(f"{rid}: refused request has {kinds}")
            continue
        if kinds != ["ASSIGN", "PICKUP", "DROPOFF"]:
            problems.append(f"{rid}: events {kinds}")
            continue
        a, p, d = rs
        if not (a["elevator_id"] == p["elevator_id"] == d["elevator_id"]):
            problems.append(f"{rid}: elevator changed")
        if int(p["floor"]) != int(a["src"]) or int(d["floor"]) != int(a["dst"]):
            problems.append(f"{rid}: wrong pickup or drop-off floor")
        if not float(a["time_s"]) <= float(p["time_s"]) <= float(d["time_s"]):
            problems.append(f"{rid}: times out of order")
    return problems


def read_rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def event_rows(events) -> list[dict]:
    """Events in output order, as CSV-like dicts (for the oracle without files)."""
    from app.elevator_sim.output import OUTPUT_HEADER, _KIND_ORDER, natural_key
    ev = sorted(events, key=lambda e: (round(e.time_s, 2), _KIND_ORDER[e.kind],
                                       natural_key(e.request.request_id)))
    return [dict(zip(OUTPUT_HEADER, e.to_row())) for e in ev]
