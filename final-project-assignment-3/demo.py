"""Repeat our experiment on this computer and compare every run with the saved results.

    python demo.py           a sample of the runs, in plain Python; no compiler needed
    python demo.py --full    all 79,200 runs of both stages (about 80 minutes on our computer)

At the end both open a page that shows the two methods side by side. It is recorded from runs made
at that moment. The saved results are only read; everything new is written to build/.
"""
import argparse
import subprocess
import sys
import webbrowser
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
from pathlib import Path

import fetch

if not fetch.TARGET.exists():                    # the simulator of the paper
    fetch.main()

import grid                                      # noqa: E402
import record                                    # noqa: E402
from fast import LIBRARY                         # noqa: E402
from grid import CARS, HEIGHTS, LOADS, SCENARIO, TRAFFIC, difference, load_rows, table  # noqa: E402

ROOT = Path(__file__).resolve().parent
REPEATED = ROOT / "build" / "reproduced"
OURS = 0.15                                      # load price of our method; 0 is DCS
COMPILER = "ziglang==0.17.1"
PLAIN_PYTHON = partial(grid.job, simulator=grid.CountedPython)
# every building and every traffic once; the six loads take turns
SAMPLE = [(f, c, p, LOADS[(i + i // 6) % 6]) for i, (f, c, p) in enumerate(product(HEIGHTS, CARS, TRAFFIC))]


def by_run(rows):
    return {(*(r[c] for c in SCENARIO), r["rep"], r["price"]): r for r in rows}


def compare(rows, saved):
    """(number of runs equal to the saved ones in every column, the runs that are not)"""
    saved = by_run(saved)
    different = [k for k, r in by_run(rows).items() if saved.get(k) != r]
    return len(rows) - len(different), different


def tell(rows, saved):
    """Print the comparison. True if every run is equal."""
    equal, different = compare(rows, saved)
    print(f"{equal:,} of {len(rows):,} runs are equal to the saved results, in every column.")
    old, new = by_run(saved), by_run(rows)
    for k in different[:5]:
        print(f"   DIFFERENT {k}: RT900 {new[k]['RT900']} now, {old[k]['RT900'] if k in old else 'nothing'} saved")
    return not different


def result(rows, title, price=OURS):
    """The main result: our method against DCS."""
    prices, values = table(rows, "RT900")
    diff = difference(values)[:, prices.index(price)]
    print(f"\n{title}\nMean time from the call to the target floor, our method against DCS (below 0: ours is faster)")
    print(f"{'':10}" + "".join(f"{f'load {x:.0%}':>12}" for x in LOADS))
    for t in TRAFFIC:
        cells = [diff[[sc[2:] == (t, x) for sc in grid.GRID]].mean() for x in LOADS]
        print(f"{t:10}" + "".join(f"{v:+11.1f}%" for v in cells))
    print(f"all scenarios: {diff.mean():+.1f} %; ours is faster in {(diff < 0).sum()} of {len(diff)}")


def sample():
    jobs = sorted((("check", sc, 0, (0.0, OURS)) for sc in SAMPLE), key=lambda j: -j[1][0] * j[1][1] * j[1][3])
    print(f"Repeating {2 * len(jobs)} of the 21,600 runs of the check in plain Python ...", flush=True)
    with ProcessPoolExecutor(grid.WORKERS) as pool:
        rows = [r for part in pool.map(PLAIN_PYTHON, jobs) for r in part]
    saved = load_rows("check")
    good = tell(rows, saved)
    result(saved, "The saved results of the whole check (20 buildings, 21,600 runs)")
    return good


def build_core():
    """Build core.cpp from its source. False if that is not possible here."""
    if not LIBRARY.exists():
        print("Building core.cpp (the first time, the compiler is installed: about 400 MB) ...", flush=True)
        LIBRARY.parent.mkdir(exist_ok=True)
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", COMPILER], check=True)
            subprocess.run([sys.executable, "-m", "ziglang", "c++", "-std=c++17", "-O2", "-ffp-contract=off",
                            "-mcpu=baseline", "-shared", "-o", str(LIBRARY), str(ROOT / "core.cpp")], check=True)
        except (OSError, subprocess.CalledProcessError) as error:
            LIBRARY.unlink(missing_ok=True)
            print(f"   not possible here: {error}")
            return False
    print("Does core.cpp choose like the Python code?", flush=True)
    jobs = [(sc, OURS) for sc in SAMPLE if sc[3] <= 1]
    with ProcessPoolExecutor(grid.WORKERS) as pool:
        checked = list(pool.map(grid.verify_choice, jobs))
    equal = sum(same for same, _ in checked)
    print(f"   {equal} of {len(jobs)} runs equal ({sum(n for _, n in checked):,} choices)")
    return equal == len(jobs)


def full():
    if build_core():
        work = grid.job
    else:
        work = PLAIN_PYTHON
        print("Going on in plain Python: the same results, but many times slower.")
    REPEATED.mkdir(parents=True, exist_ok=True)
    good, prices = True, grid.PRICES
    for stage in ("search", "check"):
        print(f"\nStage {stage}")
        rows = grid.simulate(stage, prices, work)
        grid.save(REPEATED / f"grid-{stage}.csv.gz", rows)
        print("problems:", grid.problems(rows, prices, grid.REPS) or "none")
        good &= tell(rows, load_rows(stage))
        if stage == "search":                    # the price is chosen again, from the repeated runs
            tried, values = table(rows, "RT900")
            chosen = grid.choose(tried, difference(values))
            print(f"load price chosen from these runs: {chosen:g}")
            prices = grid.check_prices(chosen)
    result(rows, "The repeated check, calculated from the runs of this computer", chosen)
    return good


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Repeat our experiment and compare it with the saved results.")
    parser.add_argument("--full", action="store_true", help="all 79,200 runs, about 80 minutes")
    parser.add_argument("--no-browser", action="store_true", help="write the page, but do not open it")
    args = parser.parse_args()
    good = full() if args.full else sample()
    print("\nEverything is equal." if good else "\nSOME RUNS ARE DIFFERENT, see above.")
    print("\nRecording the page ...", flush=True)
    page = record.make_page()
    print(f"The page: {page}")
    if not args.no_browser:
        webbrowser.open(page.as_uri())
    sys.exit(not good)
