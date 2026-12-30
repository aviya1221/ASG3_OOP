r"""Does the ESP32 allocate like the PC? (NFR-03, ADR-5; TC-040, TC-045)

Two checks, from the repository root:

    # TC-040: the run file in PC-only mode and in HIL mode; output CSVs compared
    python -m app.elevator_sim.parity config/run-hil.json

    # every decision of the evaluation scenarios (doc 07): at each request the PC
    # method and the link answer the same state; the PC answer drives the run
    # (needs a run file with a generator section, so config/run.json, not run-hil.json)
    python -m app.elevator_sim.parity config/run.json --scenarios --transport wifi --seeds 1-3
    python -m app.elevator_sim.parity config/run.json --scenarios --transport process

    # other settings of `weighted` (presets of doc 07 ADR-7)
    python -m app.elevator_sim.parity config/run.json --scenarios --transport process \
           --methods weighted --preset smooth_ride

`--transport` replaces the run file's transport: `wifi` (the board), `loopback`
(PC copy of the firmware) or `process` (the firmware's C++ core built for the PC,
firmware/README.md "Check the port on the PC").
"""
from __future__ import annotations

import argparse
import csv
import logging
import sys
import time
from dataclasses import replace
from pathlib import Path

from .allocation import BOARD_METHODS, REGISTRY, AllocationGateway, Allocator
from .batch import LOADS, PROFILES
from .config import ConfigLoader, LinkConfig
from .engine import SimulationEngine
from .link import (DEFAULT_WIFI_ADDRESS, LinkClient, LoopbackTransport, ProcessTransport,
                   WifiTransport)
from .requests import RequestGenerator, boarding_draws
from .run import RunController
from .weighted import PRESETS

HOST_BUILD = Path(__file__).resolve().parents[2] / "firmware" / "host" / "build" / "host_service.exe"


def make_transport(kind: str, link: LinkConfig, command: str | None = None):
    if kind == "wifi":
        return WifiTransport(link.address or DEFAULT_WIFI_ADDRESS)
    if kind == "loopback":
        return LoopbackTransport()
    if kind == "process":
        exe = Path(command) if command else HOST_BUILD
        if not exe.exists():
            raise FileNotFoundError(f"{exe}: build the C++ core first (firmware/README.md)")
        return ProcessTransport([str(exe)])
    raise ValueError(f"unknown transport {kind!r}")


class CompareAllocator(Allocator):
    """Asks both the PC method and the link; returns the PC answer, records mismatches."""

    def __init__(self, pc: Allocator, link: LinkClient):
        self.pc, self.link = pc, link
        self.decisions = 0
        self.mismatches: list[dict] = []
        self.NAME = pc.name()

    def allocate(self, request, state):
        a = self.pc.allocate(request, state)
        b = self.link.allocate(request, state)
        self.decisions += 1
        if a != b:
            self.mismatches.append({"request": request.request_id, "pc": a, "esp32": b,
                                    "n": self.link.n})
        return a


def _assign_rows(path: Path) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as f:
        return {r["request_id"]: r["elevator_id"] for r in csv.DictReader(f) if r["event"] == "ASSIGN"}


def check_run(run_file: str, transport=None) -> tuple[bool, str]:
    """TC-040: same run file, PC-only and HIL; ASSIGN rows and whole CSVs compared."""
    rc = ConfigLoader.load_run_config(run_file)
    name = rc.run_name
    pc = RunController()
    _, s_pc, csv_pc, _ = pc.run(run_file, run_name=f"{name}-pc", pc_only=True)
    hil = RunController()
    t0 = time.perf_counter()
    result, s_hil, csv_hil, _ = hil.run(run_file, run_name=name, transport=transport)
    wall = time.perf_counter() - t0
    a_pc, a_hil = _assign_rows(csv_pc), _assign_rows(csv_hil)
    same = sum(1 for k, v in a_pc.items() if a_hil.get(k) == v)
    identical = csv_pc.read_bytes() == csv_hil.read_bytes()
    st = hil.link.stats()
    ok = (not result.stopped_early and same == len(a_pc) == len(a_hil) and identical
          and st["resends"] == 0)
    lines = [
        f"# ESP32 parity: {name} ({s_hil['allocator']})", "",
        f"- PC-only output: `{csv_pc.as_posix()}`; HIL output: `{csv_hil.as_posix()}`",
        f"- Firmware {st['firmware']}; HIL wall time {wall:.1f} s",
        f"- ASSIGN rows with the same elevator: {same} / {len(a_pc)} (HIL rows: {len(a_hil)})",
        f"- Output CSVs byte-identical: {'yes' if identical else 'no'}",
        f"- W: PC {s_pc['metrics']['total_s']} s, HIL {s_hil['metrics']['total_s']} s",
        f"- Round trip: median {st['round_trip_ms_median']} ms, max {st['round_trip_ms_max']} ms; "
        f"timeouts {st['timeouts']}, resends {st['resends']}, rejected {st['rejected']}, "
        f"reconnects {st['reconnects']}",
        f"- Result: {'PASS' if ok else 'FAIL'} (TC-040)",
    ]
    if result.error:
        lines.append(f"- Run stopped: {result.error}")
    return ok, "\n".join(lines) + "\n"


def check_scenarios(run_file: str, transport, seeds, methods, profiles=PROFILES, loads=LOADS,
                    progress=None, settings=None) -> tuple[bool, str]:
    """Every allocation decision of the evaluation scenarios, PC method vs. link.
    `settings` (WeightedConfig) replaces the run file's settings of `weighted`."""
    rc = ConfigLoader.load_run_config(run_file)
    building = ConfigLoader.load_building(rc.simulation_config)
    if rc.generator is None:
        raise ValueError(f"{run_file}: --scenarios needs a run file with a generator section")
    rows, all_ok = [], True
    settings = settings or rc.weighted
    link = LinkClient(transport, building, rc.passenger_weight_kg, rc.link.timeout_ms,
                      rc.link.max_retries, settings)
    transport.open()
    try:
        for method in methods:
            link.method = method
            link._hello()
            decisions, mismatches, t0 = 0, [], time.perf_counter()
            rt_start = len(link.round_trips_ms)
            for profile in profiles:
                for rate in loads:
                    for seed in seeds:
                        b = replace(building, seed=seed)
                        gen = RequestGenerator(b, replace(rc.generator, profile=profile,
                                                          arrivals_per_minute=rate))
                        requests = gen.requests()
                        pc = REGISTRY.get(method, b, rc.passenger_weight_kg, settings)
                        cmp = CompareAllocator(pc, link)
                        engine = SimulationEngine(b, replace(rc, method=method),
                                                  AllocationGateway(cmp, b),
                                                  boarding_draws(requests, seed),
                                                  getattr(pc, "planner", None))
                        engine.run(requests)
                        decisions += cmp.decisions
                        mismatches += [dict(m, profile=profile, rate=rate, seed=seed)
                                       for m in cmp.mismatches]
                        if progress:
                            progress(method, profile, rate, seed, cmp.decisions, len(cmp.mismatches))
            rt = sorted(link.round_trips_ms[rt_start:])
            rows.append((method, decisions, mismatches, rt, time.perf_counter() - t0))
            all_ok &= not mismatches
    finally:
        transport.close()
    st = link.stats()
    out = [f"# ESP32 parity over the evaluation scenarios", "",
           f"Run file `{Path(run_file).as_posix()}`, transport `{type(transport).__name__}`, "
           f"firmware {st['firmware']}; profiles {', '.join(profiles)}; loads "
           f"{', '.join(f'{x:g}' for x in loads)} calls/min; seeds {seeds[0]}..{seeds[-1]}.",
           "At every request the PC method and the link answer the same state; the PC answer "
           "drives the run, so every later state is the PC's (NFR-03, ADR-5).",
           *([f"Settings of `weighted`: floor {settings.floor_weight:g}, cabin {settings.cabin_weight:g}, "
              f"detours {'allowed' if settings.allow_detour else 'not allowed'}, "
              f"load price {settings.load_price:g}."] if "weighted" in methods else []), "",
           "| Method | Decisions | Different answers | Round trip median (ms) | Max (ms) | Time (s) |",
           "|--------|----------:|------------------:|----------------------:|---------:|---------:|"]
    for method, n, mm, rt, wall in rows:
        med = f"{rt[len(rt) // 2]:.2f}" if rt else "-"
        mx = f"{rt[-1]:.2f}" if rt else "-"
        out.append(f"| `{method}` | {n} | {len(mm)} | {med} | {mx} | {wall:.0f} |")
    out += ["", f"Link: {st['timeouts']} timeouts, {st['resends']} resends, {st['rejected']} rejected.",
            f"Result: {'PASS' if all_ok else 'FAIL'}."]
    for method, n, mm, rt, wall in rows:
        for m in mm[:10]:
            out.append(f"- `{method}` {m['profile']} {m['rate']:g}/min seed {m['seed']} "
                       f"{m['request']}: PC {m['pc']}, ESP32 {m['esp32']}")
    return all_ok, "\n".join(out) + "\n"


def _seeds(text: str) -> list[int]:
    a, _, b = text.partition("-")
    return list(range(int(a), int(b or a) + 1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="parity", description=__doc__.split("\n\n")[0])
    ap.add_argument("run_file")
    ap.add_argument("--scenarios", action="store_true", help="every decision of the evaluation scenarios")
    ap.add_argument("--transport", choices=["wifi", "loopback", "process"],
                    help="replace the run file's transport")
    ap.add_argument("--cmd", help="process transport: program to run (default: host build)")
    ap.add_argument("--seeds", default="1-10", help="scenarios: seed range, e.g. 1-3")
    ap.add_argument("--methods", default=",".join(BOARD_METHODS))
    ap.add_argument("--preset", choices=sorted(PRESETS),
                    help="scenarios: settings of `weighted` (default: the run file's)")
    ap.add_argument("--out", help="also write the report to this Markdown file")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    rc = ConfigLoader.load_run_config(args.run_file)
    kind = args.transport or rc.link.transport
    try:
        transport = make_transport(kind, rc.link, args.cmd)
        if args.scenarios:
            def progress(method, profile, rate, seed, n, bad):
                print(f"{method:15s} {profile:12s} {rate:4g}/min seed {seed:2d}: {n:5d} decisions, "
                      f"{bad} different", file=sys.stderr)
            ok, report = check_scenarios(args.run_file, transport, _seeds(args.seeds),
                                         args.methods.split(","), progress=progress,
                                         settings=PRESETS.get(args.preset))
        else:
            ok, report = check_run(args.run_file, transport)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(report, encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
