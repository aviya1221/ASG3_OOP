"""Pilot runs on separate passengers, before the official run.

    python pilot.py rules      which rule for passengers between two zones suits Zoning best?
    python pilot.py compare    first look: our method against Zoning
    python pilot.py prices     does another load price help our method? (run `compare` first)
    add --report to print the tables again from the saved results

Written before any result was seen:
- Pilot passengers only: seed key (9999, building, scenario, repetition), never the official 2027.
- 36 scenarios: 3 buildings x up-peak and down-peak x 6 loads. All methods get the same passengers.
- Score of a run: RT900, the mean time from the call to the target floor, where a passenger who
  needs more than 900 s counts as 900 s.
- In each scenario a rule is compared with the best rule there (percent above it). The rule with
  the lowest mean over the 36 scenarios is chosen. One rule serves both patterns.
- `compare` uses the load price already set in the project, 0.25.
Written after `compare` (losses in heavy up-peak) and before `prices` was run:
- The load price with the lowest mean RT900 difference against Zoning over the 36 scenarios is
  chosen. One price serves all scenarios, because our method does not know the pattern.
The full story is in notes/pilot-log.md.
"""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np

from bench import BUILDINGS, ROOT, SCEN, SCENARIOS, T_END, summarise
from liftsim import PATTERNS, generate_arrivals, handling_capacity
from ours import OurSim
from zoning import BETWEEN_ZONES, PEAKS, ZoningSim

WORKERS = 6
LOAD_PRICE = 0.25                                                       # of `compare`; `prices` chose 0.1
ZONING_RULE = "faster"                                                  # chosen by `rules`
MODES = {"rules": (BETWEEN_ZONES, 20), "compare": (("zoning", "ours"), 5),       # methods, repetitions
         "prices": (("ours-0.1", "ours-0.5", "ours-1.0"), 5)}
PEAK_SCENARIOS = [(b, s) for b, s in SCENARIOS if SCEN[s][1] in PEAKS]


def passengers(b, s, rep):
    _, pattern, load = SCEN[s]
    rate = load * handling_capacity(BUILDINGS[b])["HC5"] / 300.0
    return generate_arrivals(BUILDINGS[b].floors, PATTERNS[pattern], rate, T_END, (9999, b, s, rep))


def measure(b, s, rep, method, sim):
    """Run a prepared simulation; one line of the results file."""
    _, pattern, load = SCEN[s]
    table = sim.run().passenger_table()
    res = summarise(table, T_END)["all"]
    measured = (table["t"] >= 300) & (table["t"] < 3600)
    arrived_in_900 = table["alight"] - table["t"] <= 900                 # False if never arrived
    return {"building": BUILDINGS[b].name, "pattern": pattern, "load": load, "rep": rep,
            "method": method, "n": res["n"], "RT900": res["RT900"], "R600": res["R600"],
            "over_900": 1 - arrived_in_900[measured].mean()}


def job(args):
    """One run of one method."""
    b, s, rep, method = args
    stream = passengers(b, s, rep)
    if method.startswith("ours"):                                       # "ours" or "ours-<load price>"
        price = float(method.partition("-")[2] or LOAD_PRICE)
        sim = OurSim(BUILDINGS[b], stream, T_END, load_price=price)
    else:
        rule = ZONING_RULE if method == "zoning" else method
        sim = ZoningSim(BUILDINGS[b], stream, T_END, SCEN[s][1], rule)
    return measure(b, s, rep, method, sim)


def run(mode):
    methods, reps = MODES[mode]
    jobs = [(b, s, rep, m) for (b, s), rep, m in product(PEAK_SCENARIOS, range(reps), methods)]
    slow_first = sorted(jobs, key=lambda j: (j[3].startswith("ours"), SCEN[j[1]][2] * BUILDINGS[j[0]].floors),
                        reverse=True)                                   # keeps all workers busy
    with ProcessPoolExecutor(WORKERS) as pool:
        done = dict(zip(slow_first, pool.map(job, slow_first, chunksize=8 if mode == "rules" else 1)))
    return [done[j] for j in jobs]


def results_file(mode):
    return ROOT / "results" / f"pilot-{mode}.csv"


def save(path, rows):
    path.parent.mkdir(exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def load_rows(path):
    text = ("building", "pattern", "method")
    with open(path, encoding="utf-8") as fh:
        return [{k: v if k in text else float(v) for k, v in r.items()} for r in csv.DictReader(fh)]


def table(rows, column, methods):
    """Scenarios, and values[scenario, repetition, method]."""
    value = {(r["building"], r["pattern"], r["load"], r["rep"], r["method"]): r[column] for r in rows}
    scenarios = sorted({k[:3] for k in value})
    reps = sorted({k[3] for k in value})
    return scenarios, np.array([[[value[(*sc, rep, m)] for m in methods] for rep in reps]
                                for sc in scenarios])


def groups(scenarios):
    """(name, selected scenarios) for the summary lines."""
    yield "all", [True] * len(scenarios)
    for column in (1, 0, 2):
        for name in sorted({sc[column] for sc in scenarios}):
            yield str(name), [sc[column] == name for sc in scenarios]


def report_rules(rows):
    scenarios, values = table(rows, "RT900", BETWEEN_ZONES)
    over = table(rows, "over_900", BETWEEN_ZONES)[1].mean(axis=(0, 1))
    rt = values.mean(axis=1)
    worse = 100 * (rt / rt.min(axis=1, keepdims=True) - 1)

    head = "".join(f"{rule:>13}" for rule in BETWEEN_ZONES)
    print(f"RT900 in seconds, mean of {values.shape[1]} repetitions\n{'':22}{head}")
    for sc, line in zip(scenarios, rt):
        print(f"{sc[0]:4}{sc[1]:10}{sc[2]:<8}" + "".join(f"{v:13.1f}" for v in line))
    print(f"\nPercent above the best rule of the scenario\n{'':22}{head}")
    for name, pick in groups(scenarios):
        print(f"{name:22}" + "".join(f"{v:13.2f}" for v in worse[pick].mean(axis=0)))
    wins = np.bincount(rt.argmin(axis=1), minlength=len(BETWEEN_ZONES))
    print(f"{'scenarios won':22}" + "".join(f"{v:13d}" for v in wins))
    print(f"{'over 900 s, % people':22}" + "".join(f"{100 * v:13.2f}" for v in over))
    print("\nchosen:", BETWEEN_ZONES[worse.mean(axis=0).argmin()])


def report_compare(rows):
    methods = MODES["compare"][0]
    scenarios, values = table(rows, "RT900", methods)
    rt = values.mean(axis=1)
    wait = table(rows, "R600", methods)[1].mean(axis=1)
    over = 100 * table(rows, "over_900", methods)[1].mean(axis=1)
    diff_rt = 100 * (rt[:, 1] / rt[:, 0] - 1)
    diff_wait = 100 * (wait[:, 1] / wait[:, 0] - 1)
    better = (values[:, :, 1] < values[:, :, 0]).sum(axis=1)

    print(f"Mean of {values.shape[1]} repetitions. Differences are ours against Zoning: "
          "below 0 our method is faster.\n")
    print(f"{'':20}{'RT900 (s)':^20}{'':9}{'runs':>6}{'wait R600 (s)':^22}{'':9}{'over 900 s (%)':^18}")
    print(f"{'':20}" + f"{'zoning':>10}{'ours':>10}{'diff':>9}{'won':>6}{'zoning':>11}{'ours':>11}"
          f"{'diff':>9}{'zoning':>9}{'ours':>9}")
    for i, sc in enumerate(scenarios):
        print(f"{sc[0]:4}{sc[1]:10}{sc[2]:<6}{rt[i, 0]:10.1f}{rt[i, 1]:10.1f}{diff_rt[i]:+8.1f}%"
              f"{better[i]:6d}{wait[i, 0]:11.1f}{wait[i, 1]:11.1f}{diff_wait[i]:+8.1f}%"
              f"{over[i, 0]:9.2f}{over[i, 1]:9.2f}")
    print(f"\n{'mean difference':20}{'RT900':>9}{'wait':>9}{'scenarios won':>16}{'over 900 s: zoning, ours':>28}")
    for name, pick in groups(scenarios):
        won = f"{(diff_rt[pick] < 0).sum()} of {sum(pick)}"
        print(f"{name:20}{diff_rt[pick].mean():+8.1f}%{diff_wait[pick].mean():+8.1f}%{won:>16}"
              f"{over[pick, 0].mean():18.2f}{over[pick, 1].mean():10.2f}")


def report_prices(rows):
    """The new prices next to 0.25 and Zoning, which come from the `compare` results."""
    methods = ("zoning", "ours-0.1", "ours", "ours-0.5", "ours-1.0")
    names = ("0.1", "0.25", "0.5", "1.0")
    rows = rows + load_rows(results_file("compare"))
    scenarios, values = table(rows, "RT900", methods)
    rt = values.mean(axis=1)
    over = 100 * table(rows, "over_900", methods)[1].mean(axis=(0, 1))
    wait = table(rows, "R600", methods)[1].mean(axis=1)
    diff = 100 * (rt[:, 1:] / rt[:, :1] - 1)
    diff_wait = 100 * (wait[:, 1:] / wait[:, :1] - 1)

    head = "".join(f"{name:>10}" for name in names)
    print(f"RT900 of our method against Zoning, by load price; mean of {values.shape[1]} repetitions, "
          f"below 0 our method is faster\n{'':22}{head}{'zoning (s)':>14}")
    for sc, line, base in zip(scenarios, diff, rt[:, 0]):
        print(f"{sc[0]:4}{sc[1]:10}{sc[2]:<8}" + "".join(f"{v:+9.1f}%" for v in line) + f"{base:14.1f}")
    print()
    for name, pick in groups(scenarios):
        print(f"{name:22}" + "".join(f"{v:+9.1f}%" for v in diff[pick].mean(axis=0)))
    print(f"{'scenarios won':22}" + "".join(f"{v:10d}" for v in (diff < 0).sum(axis=0)))
    print(f"{'wait R600, all':22}" + "".join(f"{v:+9.1f}%" for v in diff_wait.mean(axis=0)))
    print(f"{'over 900 s, % people':22}" + "".join(f"{v:10.2f}" for v in over[1:]) + f"{over[0]:14.2f}")
    print("\nlowest mean difference:", names[diff.mean(axis=0).argmin()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pilot runs on separate passengers.")
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--report", action="store_true", help="only print the saved results")
    args = parser.parse_args()
    if not args.report:
        save(results_file(args.mode), run(args.mode))
    reports = {"rules": report_rules, "compare": report_compare, "prices": report_prices}
    reports[args.mode](load_rows(results_file(args.mode)))
