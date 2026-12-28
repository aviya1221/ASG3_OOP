"""The official run. All rules were fixed before it, in PROTOCOL.md.

    python official.py trial     the same code on pilot passengers; must repeat the pilot's numbers
    python official.py run       the official run, once; saves and checks the results, prints no result
    python official.py report    print the tables from the saved results
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np

from bench import BUILDINGS, ROOT, SCEN, T_END, arrivals
from ours import OurSim
from pilot import PEAK_SCENARIOS, WORKERS, groups, load_rows, measure, passengers, results_file, save, table
from zoning import ZoningSim

METHODS = ("zoning", "ours")
BETWEEN_ZONES = "faster"
LOAD_PRICE = 0.1
REPS = {"trial": 5, "run": 20}
RESAMPLES, BOOTSTRAP_SEED = 10_000, 1
RESULTS = ROOT / "results" / "official.csv"


def job(args):
    """One run of one method."""
    mode, b, s, rep, method = args
    stream = (arrivals if mode == "run" else passengers)(b, s, rep)
    if method == "ours":
        sim = OurSim(BUILDINGS[b], stream, T_END, load_price=LOAD_PRICE)
    else:
        sim = ZoningSim(BUILDINGS[b], stream, T_END, SCEN[s][1], BETWEEN_ZONES)
    return measure(b, s, rep, method, sim)


def run(mode):
    jobs = [(mode, b, s, rep, m) for (b, s), rep, m in product(PEAK_SCENARIOS, range(REPS[mode]), METHODS)]
    slow_first = sorted(jobs, key=lambda j: (j[4] == "ours", SCEN[j[2]][2] * BUILDINGS[j[1]].floors),
                        reverse=True)                                   # keeps all workers busy
    with ProcessPoolExecutor(WORKERS) as pool:
        done = dict(zip(slow_first, pool.map(job, slow_first)))
    return [done[j] for j in jobs]


def problems(rows, reps):
    """What is wrong with the results (PROTOCOL.md, section 8). Empty if they are complete."""
    found = []
    expected = {(BUILDINGS[b].name, SCEN[s][1], SCEN[s][2], rep, m)
                for (b, s), rep, m in product(PEAK_SCENARIOS, range(reps), METHODS)}
    keys = [(r["building"], r["pattern"], r["load"], r["rep"], r["method"]) for r in rows]
    if len(keys) != len(set(keys)):
        found.append("repeated runs")
    if set(keys) != expected:
        found.append("missing or unknown runs")
    if not all(np.isfinite(r[c]) for r in rows for c in ("n", "RT900", "R600", "over_900")):
        found.append("missing values")
    measured = {}
    for k, r in zip(keys, rows):
        measured.setdefault(k[:4], set()).add(r["n"])
    if any(len(n) > 1 for n in measured.values()):
        found.append("the two methods did not get the same passengers")
    return found


def difference(values):
    """Percent difference of ours against Zoning, per scenario; below 0 our method is faster.
    values[..., repetition, method]"""
    mean = values.mean(axis=-2)
    return 100 * (mean[..., 1] / mean[..., 0] - 1)


def resampled(values):
    """difference() for every bootstrap sample: [sample, scenario]. The repetitions are drawn
    within each scenario, and both methods use the same ones."""
    n_scenarios, reps, _ = values.shape
    draw = np.random.default_rng(BOOTSTRAP_SEED).integers(reps, size=(RESAMPLES, n_scenarios, reps))
    return difference(values[np.arange(n_scenarios)[None, :, None], draw])


def interval(samples, pick):
    """95 % interval of the mean difference over the picked scenarios."""
    return np.percentile(samples[:, pick].mean(axis=1), [2.5, 97.5])


def verdict(low, high):
    return "our method won" if high < 0 else "Zoning won" if low > 0 else "no decision"


def report(rows):
    scenarios, rt = table(rows, "RT900", METHODS)
    wait = table(rows, "R600", METHODS)[1]
    over = 100 * table(rows, "over_900", METHODS)[1].mean(axis=1)
    diff, diff_wait, samples = difference(rt), difference(wait), resampled(rt)
    rt_mean, wait_mean = rt.mean(axis=1), wait.mean(axis=1)

    print(f"Mean of {rt.shape[1]} repetitions. diff = ours against Zoning, below 0 our method is faster.\n")
    print(f"{'':20}{'RT900 (s)':^20}{'':9}{'wait R600 (s)':^22}{'':9}{'over 900 s (%)':^18}")
    print(f"{'':20}{'zoning':>10}{'ours':>10}{'diff':>9}{'zoning':>11}{'ours':>11}{'diff':>9}{'zoning':>9}{'ours':>9}")
    for i, sc in enumerate(scenarios):
        print(f"{sc[0]:4}{sc[1]:10}{sc[2]:<6}{rt_mean[i, 0]:10.1f}{rt_mean[i, 1]:10.1f}{diff[i]:+8.1f}%"
              f"{wait_mean[i, 0]:11.1f}{wait_mean[i, 1]:11.1f}{diff_wait[i]:+8.1f}%"
              f"{over[i, 0]:9.2f}{over[i, 1]:9.2f}")
    print(f"\n{'mean difference':18}{'RT900':>9}{'95 % interval':>20}{'won by ours':>14}{'wait':>9}"
          f"{'over 900 s: zoning, ours':>27}")
    for name, pick in groups(scenarios):
        pick = np.array(pick)
        low, high = interval(samples, pick)
        won = f"{(diff[pick] < 0).sum()} of {pick.sum()}"
        print(f"{name:18}{diff[pick].mean():+8.1f}%{f'{low:+.1f} to {high:+.1f}':>20}{won:>14}"
              f"{diff_wait[pick].mean():+8.1f}%{over[pick, 0].mean():17.2f}{over[pick, 1].mean():10.2f}")
    print("\nverdict:", verdict(*interval(samples, np.full(len(scenarios), True))))


def trial():
    """Every value must equal the pilot's, which was run by other code."""
    rows = run("trial")
    pilot = {(r["building"], r["pattern"], r["load"], r["rep"], r["method"].partition("-")[0]): r
             for r in load_rows(results_file("prices")) if r["method"] == "ours-0.1"}
    pilot |= {(r["building"], r["pattern"], r["load"], r["rep"], "zoning"): r
              for r in load_rows(results_file("compare")) if r["method"] == "zoning"}
    columns = ("n", "RT900", "R600", "over_900")
    same = sum(all(r[c] == pilot[r["building"], r["pattern"], r["load"], r["rep"], r["method"]][c]
                   for c in columns) for r in rows)
    print(f"{same} of {len(rows)} runs equal the pilot exactly; problems: {problems(rows, REPS['trial']) or 'none'}\n")
    report(rows)


def official():
    if RESULTS.exists():
        raise SystemExit(f"{RESULTS.name} exists. The official run is done once (PROTOCOL.md, section 7).")
    save(RESULTS, run("run"))
    rows = load_rows(RESULTS)
    print(f"{len(rows)} runs saved to {RESULTS.name}; problems: {problems(rows, REPS['run']) or 'none'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="The official run (PROTOCOL.md).")
    parser.add_argument("mode", choices=("trial", "run", "report"))
    mode = parser.parse_args().mode
    if mode == "report":
        report(load_rows(RESULTS))
    else:
        {"trial": trial, "run": official}[mode]()
