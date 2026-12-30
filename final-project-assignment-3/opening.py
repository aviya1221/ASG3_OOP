"""One more check, added after the paper was reviewed: an inaccuracy in the plans of liftsim.
It does not change any earlier result. See PROTOCOL-DCS.md, section 13.

    python opening.py run       about 20 minutes
    python opening.py report

While the doors of a car open, liftsim plans a second, later stop on the same floor for the people who
are getting out. Both methods use these plans. Here they are planned only once, and everything else is
as in the check (grid.py, stage 2): the same scenarios, passengers and repetitions.
"""
import argparse
import csv
import gzip
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import fast
import grid
from bench import ROOT
from grid import CountedSim, GRID, REPS, SCENARIO, difference, resampled, save, table
from ours import OurSim

WORKERS = 6
SMALL, OURS = 0.05, 0.15
PRICES = (0.0, SMALL, OURS)
OPENING, TRANSFER = 2, 3                         # door states of liftsim
FILE = ROOT / "results" / "opening.csv.gz"
CORRECTED = ROOT / "build" / "core-opening.dll"


class OnceSim(OurSim):
    """Our method in Python, with the people who are getting out planned only once."""

    def _plan(self, c, extra=None):
        floor = c.floor
        if c.status != OPENING or not c.ndest[floor]:
            return super()._plan(c, extra)
        before = c.status, c.door_t, c.load, c.ndest[floor], c.dsize[floor]
        boarding = len(self.queue[floor][0 if c.serve == 1 else 1]) if c.serve else 0
        c.status = TRANSFER                                  # the doors are open and they are out ...
        c.door_t += (c.ndest[floor] + boarding) * self.b.t_p           # ... but the stop takes as long
        c.load -= c.dsize[floor]
        c.ndest[floor] = c.dsize[floor] = 0
        try:
            return super()._plan(c, extra)
        finally:
            c.status, c.door_t, c.load, c.ndest[floor], c.dsize[floor] = before


def build():
    if not CORRECTED.exists():
        CORRECTED.parent.mkdir(exist_ok=True)
        subprocess.run([sys.executable, "-m", "ziglang", "c++", "-std=c++17", "-O2", "-ffp-contract=off",
                        "-mcpu=baseline", "-DLEAVING_ONCE", "-shared", "-o", str(CORRECTED),
                        str(ROOT / "core.cpp")], check=True)


def use_corrected():
    """In a worker process: core.cpp with the correction instead of the usual one."""
    fast.LIBRARY, fast.FastSim.lib = CORRECTED, None


def job(args):
    scenario, rep = args
    return grid.job(("check", scenario, rep, PRICES), CountedSim)


def run():
    if FILE.exists():
        raise SystemExit(f"{FILE.name} exists already")
    build()
    began, rows = time.time(), []
    jobs = [(sc, rep) for sc in GRID for rep in range(REPS)]
    with ProcessPoolExecutor(WORKERS, initializer=use_corrected) as pool:
        for k, found in enumerate(pool.map(job, jobs, chunksize=8), 1):
            rows += found
            if k % 720 == 0:
                print(f"{k} of {len(jobs)}, {time.time() - began:.0f} s", flush=True)
    save(FILE, rows)


def load_rows():
    with gzip.open(FILE, "rt", encoding="utf-8") as fh:
        return [{k: v if k == "pattern" else int(v) if k in ("floors", "cars", "rep") else float(v)
                 for k, v in r.items()} for r in csv.DictReader(fh)]


def report():
    traffic, loads = np.array([sc[2] for sc in GRID]), np.array([sc[3] for sc in GRID])
    morning = traffic == "uppeak"
    groups = {"all": np.full(len(GRID), True), "morning up to load 1.0": morning & (loads <= 1),
              "morning above load 1.0": morning & (loads > 1), "lunch": traffic == "lunch",
              "evening": traffic == "downpeak"}
    corrected = load_rows()
    results = [("liftsim as it is", grid.load_rows("check"), OURS), ("corrected", corrected, OURS),
               ("corrected", corrected, SMALL)]
    print(f"{len(corrected)} corrected runs. Mean difference against DCS in RT900, 95 % interval, scenarios won")
    for name, rows, price in results:
        prices, values = table(rows, "RT900")
        values = values[:, :, [list(prices).index(0.0), list(prices).index(price)]]
        diff, draws = difference(values)[:, 1], resampled(values)[:, :, 1]
        print(f"\n{name}, load price {price:g}: DCS {values[..., 0].mean():.1f} s, ours {values[..., 1].mean():.1f} s, "
              f"largest loss {diff.max():+.1f} % {GRID[diff.argmax()]}")
        for title, pick in groups.items():
            low, high = np.percentile(draws[:, pick].mean(axis=1), [2.5, 97.5])
            print(f"   {title:24}{diff[pick].mean():+6.2f} % ({low:+.2f} to {high:+.2f}), "
                  f"{(diff[pick] < 0).sum()} of {pick.sum()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("run", "report"))
    {"run": run, "report": report}[parser.parse_args().what]()
