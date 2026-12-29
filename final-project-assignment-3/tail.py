"""Two measurements that were added after the paper was reviewed, on the passengers of the check
(grid.py, stage 2). They do not change any earlier result. See PROTOCOL-DCS.md, section 12.

    python tail.py run       about 15 minutes
    python tail.py report

1. long times   The time that only 5 % of the passengers exceed, for DCS and for our method: is the
                mean better because a few passengers pay for it?
2. small weight Load price 0.05 in the 40 scenarios in which ours loses, morning above load 1.0. In
                the search it was faster than DCS there. Is it also faster with new passengers?
The report also counts from grid-check how many decisions there are for one passenger.
"""
import argparse
import csv
import gzip
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import grid
from bench import ROOT, T_END
from fast import FastSim
from grid import GRID, REPS, SCENARIO, building, difference, passengers, resampled, save, table

WORKERS = 6
START, END, LIMIT = 300, 3600, 900
OURS, SMALL = 0.15, 0.05
FILE = ROOT / "results" / "tail.csv.gz"


def is_rush(scenario):
    return scenario[2] == "uppeak" and scenario[3] > 1


RUSH = np.array([is_rush(sc) for sc in GRID])


def measure(passenger_table):
    """Mean and 95th percentile of the time from call to target floor, at most 900 s, and the 95th
    percentile of the wait. Who has not arrived or boarded counts until the end of the run."""
    t = passenger_table["t"]
    counted = (t >= START) & (t < END)

    def capped(until):
        return np.minimum(np.where(np.isfinite(until), until, T_END) - t, LIMIT)[counted]
    whole, wait = capped(passenger_table["alight"]), capped(passenger_table["board"])
    return {"n": int(counted.sum()), "RT900": whole.mean(), "T95": np.percentile(whole, 95),
            "W95": np.percentile(wait, 95)}


def job(args):
    scenario, rep = args
    stream = passengers("check", *scenario, rep)
    prices = (0.0, SMALL, OURS) if is_rush(scenario) else (0.0, OURS)
    return [dict(zip(SCENARIO, scenario)) | {"price": p, "rep": rep} | measure(
        FastSim(building(*scenario[:2]), stream, T_END, load_price=p).run().passenger_table()) for p in prices]


def run():
    if FILE.exists():
        raise SystemExit(f"{FILE.name} exists already")
    began, rows = time.time(), []
    jobs = [(sc, rep) for rep in range(REPS) for sc in GRID]
    with ProcessPoolExecutor(WORKERS) as pool:
        for k, found in enumerate(pool.map(job, jobs, chunksize=8), 1):
            rows += found
            if k % 720 == 0:
                print(f"{k} of {len(jobs)}, {time.time() - began:.0f} s", flush=True)
    save(FILE, rows)


def load_rows():
    whole = ("floors", "cars", "rep", "n")
    with gzip.open(FILE, "rt", encoding="utf-8") as fh:
        return [{k: v if k == "pattern" else int(v) if k in whole else float(v) for k, v in r.items()}
                for r in csv.DictReader(fh)]


def interval(values, pick):
    """Mean difference against DCS over the picked scenarios, and its 95 % interval."""
    low, high = np.percentile(resampled(values)[:, pick, 1].mean(axis=1), [2.5, 97.5])
    return f"{difference(values)[pick, 1].mean():+.2f} % ({low:+.2f} to {high:+.2f})"


def small_weight(rows):
    """RT900 of every scenario, [scenario, repetition, (DCS, the other method)], where the other
    method is ours, but with the small load price in the morning above load 1.0."""
    value = {(*(r[c] for c in SCENARIO), r["rep"], r["price"]): r["RT900"] for r in rows}
    return np.array([[[value[(*sc, rep, p)] for p in (0.0, SMALL if is_rush(sc) else OURS)]
                      for rep in range(REPS)] for sc in GRID])


def decisions():
    """How often a car is chosen for one passenger: more than once if a full car left without them.
    From the saved results of grid-check; the passengers are drawn again only to count them."""
    called = {(*sc, rep): len(passengers("check", *sc, rep)["t"]) for sc in GRID for rep in range(REPS)}
    print("\nDecisions per passenger (DCS, ours)")
    for name, group in (("up to load 1.0", lambda sc: sc[3] <= 1), ("morning above", is_rush),
                        ("lunch and evening above", lambda sc: sc[3] > 1 and not is_rush(sc))):
        chosen, people = {0.0: 0, OURS: 0}, 0
        for r in grid.load_rows("check"):
            sc = tuple(r[c] for c in SCENARIO)
            if r["price"] in chosen and group(sc):
                chosen[r["price"]] += r["choices"]
                people += called[(*sc, r["rep"])] * (r["price"] == 0)
        print(f"   {name:24}{chosen[0.0] / people:.2f}, {chosen[OURS] / people:.2f}")


def report():
    rows = load_rows()
    before = {(*(r[c] for c in SCENARIO), r["rep"], r["price"]): r["RT900"] for r in grid.load_rows("check")}
    again = [(r["RT900"], before[(*(r[c] for c in SCENARIO), r["rep"], r["price"])]) for r in rows if r["price"] != SMALL]
    print(f"{len(rows)} runs; {sum(np.isclose(a, b, rtol=1e-12) for a, b in again)} of {len(again)} "
          "have the same RT900 as in grid-check")
    main = [r for r in rows if r["price"] != SMALL]
    for column, title in (("T95", "time to the target floor"), ("W95", "wait")):
        values = table(main, column)[1]
        diff, mean = difference(values)[:, 1], values.mean(axis=(0, 1))
        print(f"\n5 % of the passengers need longer ({title}): DCS {mean[0]:.1f} s, ours {mean[1]:.1f} s")
        for name, pick in (("all", np.full(len(GRID), True)), ("morning above load 1.0", RUSH), ("all others", ~RUSH)):
            print(f"   {name:24}{interval(values, pick)}, better in {(diff[pick] < 0).sum()} of {pick.sum()}")
    values = small_weight(rows)
    diff = difference(values)[:, 1]
    print(f"\nLoad price {SMALL:g} in the morning above load 1.0: {interval(values, RUSH)}, "
          f"faster in {(diff[RUSH] < 0).sum()} of {RUSH.sum()}")
    print(f"with {OURS:g} everywhere else: {interval(values, np.full(len(GRID), True))}, faster in "
          f"{(diff < 0).sum()}, slower in {(diff > 0).sum()}, largest loss {diff.max():+.1f} %")
    decisions()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("run", "report"))
    {"run": run, "report": report}[parser.parse_args().what]()
