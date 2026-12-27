"""Shared access to the benchmark: its scenarios, passenger streams and published results."""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIFTSIM = ROOT / "external" / "liftsim"
if not LIFTSIM.exists():
    raise SystemExit("run fetch.py first")
sys.path.insert(0, str(LIFTSIM))

from buildings import BUILDINGS                         # noqa: E402
from liftsim import Sim                                 # noqa: E402
from liftsim.metrics import summarise                   # noqa: E402
from run_campaign import REPS, SCEN, T_END, arrivals    # noqa: E402

# the 54 scenarios with constant demand: (building index, scenario index)
SCENARIOS = [(b, s) for b in range(len(BUILDINGS)) for s in range(len(SCEN)) if SCEN[s][0] == "const"]


def key(b, s, rep, controller):
    _, pattern, load = SCEN[s]
    return BUILDINGS[b].name, pattern, load, rep, controller


def published():
    """Published results of the runs where all passengers are equal (mode FCFS-L)."""
    out = {}
    with gzip.open(LIFTSIM / "results" / "runs.jsonl.gz", "rt", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["mode"] == "FCFS-L" and r["kind"] == "const":
                out[r["building"], r["pattern"], r["load"], r["rep"], r["controller"]] = r["res"]["all"]
    return out


def run(b, s, rep, controller):
    """One run of a published controller on the published passenger stream."""
    sim = Sim(BUILDINGS[b], controller, arrivals(b, s, rep), T_END).run()
    return summarise(sim.passenger_table(), T_END)["all"]
