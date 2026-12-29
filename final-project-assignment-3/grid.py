"""Our method against DCS of the paper, in 20 buildings. All rules: PROTOCOL-DCS.md.

    python grid.py verify           before anything else: do we get the published DCS results, and
                                    does core.cpp choose like the Python code in the new buildings?
    python grid.py search           stage 1: 8 load prices, search passengers (about half an hour)
    python grid.py report search
    python grid.py check            stage 2: 3 load prices, new passengers (about 10 minutes)
    python grid.py report check

Load price 0 is DCS itself. Build core.dll first (see fast.py).
"""
import argparse
import csv
import gzip
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import product

import numpy as np

from bench import BUILDINGS, REPS as PAPER_REPS, ROOT, SCENARIOS, T_END, arrivals, key, published, summarise
from fast import FastSim
from liftsim import PATTERNS, Building, generate_arrivals, handling_capacity
from ours import OurSim

WORKERS = 6
# floors: (rated load, boarding limit, speed m/s, acceleration m/s2). The first three are the
# paper's. In the last two, a ride from the lobby to the top takes about as long as in the others.
HEIGHTS = {10: (13, 10, 1.6, 1.0), 16: (17, 13, 2.5, 1.0), 24: (21, 16, 3.5, 1.2),
           32: (21, 16, 5.0, 1.2), 40: (21, 16, 6.0, 1.2)}
CARS = (3, 4, 6, 8)
TRAFFIC = ("uppeak", "lunch", "downpeak")
LOADS = (0.5, 0.7, 0.85, 1.0, 1.15, 1.3)
SCENARIO = ("floors", "cars", "pattern", "load")
GRID = list(product(HEIGHTS, CARS, TRAFFIC, LOADS))
PRICES = (0.0, 0.02, 0.05, 0.1, 0.15, 0.25, 0.5, 1.0)
PROJECT_PRICE, OTHER_PRICE = 0.25, 0.1           # third price of the check, see PROTOCOL-DCS.md
REPS = 20
SEED_KEY = {"search": 4001, "check": 4002, "verify": 4003, "why": 4004}  # never the paper's 2027
RESAMPLES, BOOTSTRAP_SEED = 10_000, 1


def building(floors, cars):
    rated, cap, v, a = HEIGHTS[floors]
    return Building(f"{floors}x{cars}", floors=floors, cars=cars, rated=rated, cap=cap, v=v, a=a,
                    pop_per_floor=50)


def passengers(stage, floors, cars, pattern, load, rep):
    b = building(floors, cars)
    seed = (SEED_KEY[stage], floors, cars, TRAFFIC.index(pattern), LOADS.index(load), rep)
    return generate_arrivals(floors, PATTERNS[pattern], load * handling_capacity(b)["HC5"] / 300.0,
                             T_END, seed)


class Counted:
    """Also counts, between 300 and 3600 s, what the cars do. Changes nothing."""

    def run(self):
        self.count = dict.fromkeys(("openings", "trips", "trip_people", "trip_floors"), 0)
        return super().run()

    def _open(self, c, sd):
        if 300 <= self.now < 3600:
            self.count["openings"] += 1
        super()._open(c, sd)

    def _start_move(self, c, d, n):
        if c.floor == 0 and c.load and 300 <= self.now < 3600:          # a full trip from the lobby
            self.count["trips"] += 1
            self.count["trip_people"] += c.load
            self.count["trip_floors"] += sum(1 for people in c.ndest if people)
        super()._start_move(c, d, n)


class CountedSim(Counted, FastSim):
    pass


class CountedPython(Counted, OurSim):
    """The same without core.cpp: slower, no compiler needed."""


def job(args, simulator=CountedSim):
    """All load prices on the same passengers: one line of the results file for each price."""
    stage, scenario, rep, prices = args
    stream, rows = passengers(stage, *scenario, rep), []
    for price in prices:
        sim = simulator(building(*scenario[:2]), stream, T_END, load_price=price).run()
        table = sim.passenger_table()
        res = summarise(table, T_END)["all"]
        measured = (table["t"] >= 300) & (table["t"] < 3600)
        arrived_in_900 = table["alight"] - table["t"] <= 900             # False if never arrived
        rows.append(dict(zip(SCENARIO, scenario)) | {
            "price": price, "rep": rep, "n": res["n"], "RT900": res["RT900"], "R900": res["R900"],
            "R600": res["R600"], "over_900": 1 - arrived_in_900[measured].mean(), **sim.count,
            "choices": sim.n_alloc})
    return rows


def results_file(stage):
    return ROOT / "results" / f"grid-{stage}.csv.gz"


def save(path, rows):
    with gzip.open(path, "wt", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def load_rows(stage):
    whole = ("floors", "cars", "rep", "n", "openings", "trips", "trip_people", "trip_floors", "choices")
    with gzip.open(results_file(stage), "rt", encoding="utf-8") as fh:
        return [{k: v if k == "pattern" else int(v) if k in whole else float(v) for k, v in r.items()}
                for r in csv.DictReader(fh)]


def problems(rows, prices, reps=REPS):
    """What is wrong with the results. Empty if they are complete."""
    found = []
    keys = [(*(r[c] for c in SCENARIO), r["rep"], r["price"]) for r in rows]
    if len(keys) != len(set(keys)):
        found.append("repeated runs")
    if set(keys) != {(*sc, rep, p) for sc, rep, p in product(GRID, range(reps), prices)}:
        found.append("missing or unknown runs")
    if not all(np.isfinite(v) for r in rows for c, v in r.items() if c != "pattern"):
        found.append("missing values")
    measured = {}
    for k, r in zip(keys, rows):
        measured.setdefault(k[:-1], set()).add(r["n"])
    if any(len(n) > 1 for n in measured.values()):
        found.append("the prices did not get the same passengers")
    return found


def table(rows, column):
    """The prices, and values[scenario of GRID, repetition, price]."""
    prices = sorted({r["price"] for r in rows})
    value = {(*(r[c] for c in SCENARIO), r["rep"], r["price"]): r[column] for r in rows}
    reps = sorted({r["rep"] for r in rows})
    return prices, np.array([[[value[(*sc, rep, p)] for p in prices] for rep in reps] for sc in GRID])


def difference(values):
    """Percent difference against DCS (price 0, the first column) of the means over the
    repetitions, [scenario, price]. Below 0: faster than DCS."""
    mean = values.mean(axis=1)
    return 100 * (mean / mean[:, :1] - 1)


def resampled(values):
    """difference() for every bootstrap sample, [sample, scenario, price]. The repetitions are
    drawn within each scenario, the same ones for every price."""
    rng, reps = np.random.default_rng(BOOTSTRAP_SEED), values.shape[1]
    out = np.empty((RESAMPLES, len(values), values.shape[2]))
    for i, v in enumerate(values):
        mean = v[rng.integers(reps, size=(RESAMPLES, reps))].mean(axis=1)
        out[:, i] = 100 * (mean / mean[:, :1] - 1)
    return out


def choose(prices, diff):
    """The load price of our method: the lowest mean difference over the 360 scenarios."""
    return prices[1 + int(diff[:, 1:].mean(axis=0).argmin())]


def check_prices(chosen):
    return tuple(sorted((0.0, chosen, PROJECT_PRICE if chosen != PROJECT_PRICE else OTHER_PRICE)))


def verdict(low, high):
    return "our method won" if high < 0 else "DCS won" if low > 0 else "no decision"


def groups():
    """(name, selected scenarios) for the summary lines."""
    yield "all", np.full(len(GRID), True)
    for column, names in ((2, TRAFFIC), (3, LOADS), (0, HEIGHTS), (1, CARS)):
        for name in names:
            yield f"{SCENARIO[column]} {name}", np.array([sc[column] == name for sc in GRID])


def report_prices(rows):
    for column, title in (("RT900", "time to destination"), ("R600", "waiting time")):
        prices, values = table(rows, column)
        diff = difference(values)
        print(f"\nMean difference against DCS in {title} ({column}), %. Below 0: faster than DCS.")
        print(f"{'load price':18}" + "".join(f"{p:>9g}" for p in prices[1:]) + f"{'DCS (s)':>11}")
        for name, pick in groups():
            print(f"{name:18}" + "".join(f"{v:+9.1f}" for v in diff[pick, 1:].mean(axis=0))
                  + f"{values[pick, :, 0].mean():11.1f}")
        print(f"{'scenarios won':18}" + "".join(f"{v:9d}" for v in (diff[:, 1:] < 0).sum(axis=0)))
    print(f"\n{'over 900 s, %':18}" + "".join(
        f"{100 * v:9.2f}" for v in table(rows, "over_900")[1].mean(axis=(0, 1))) + "   (DCS first)")


def cross(diff, row, column):
    """Mean difference by two properties of the scenario."""
    names = [list(dict.fromkeys(sc[c] for sc in GRID)) for c in (row, column)]
    print(f"\n{SCENARIO[row] + ' / ' + SCENARIO[column]:18}" + "".join(f"{str(n):>9}" for n in names[1]))
    for r in names[0]:
        cells = [diff[[sc[row] == r and sc[column] == c for sc in GRID]].mean() for c in names[1]]
        print(f"{str(r):18}" + "".join(f"{v:+9.1f}" for v in cells))


def report_price(rows, price):
    """One load price against DCS, in detail."""
    prices, rt = table(rows, "RT900")
    at = prices.index(price)
    pair = rt[:, :, [0, at]]
    diff, samples = difference(pair)[:, 1], resampled(pair)[:, :, 1]
    wait = difference(table(rows, "R600")[1])[:, at]
    low, high = np.percentile(samples, [2.5, 97.5], axis=0)              # of each scenario
    print(f"\n=== Load price {price:g} against DCS, {rt.shape[1]} repetitions ===")
    print(f"{'':18}{'RT900':>9}{'95 % interval':>20}{'won':>12}{'clearly':>9}{'lost':>6}{'clearly':>9}{'wait R600':>11}")
    for name, pick in groups():
        lo, hi = np.percentile(samples[:, pick].mean(axis=1), [2.5, 97.5])
        print(f"{name:18}{diff[pick].mean():+8.1f}%{f'{lo:+.1f} to {hi:+.1f}':>20}"
              f"{f'{(diff[pick] < 0).sum()} of {pick.sum()}':>12}{(high[pick] < 0).sum():9d}"
              f"{(diff[pick] > 0).sum():6d}{(low[pick] > 0).sum():9d}{wait[pick].mean():+10.1f}%")
        if name == "all":
            decision = verdict(lo, hi)
    for row, column in ((2, 3), (0, 1), (0, 3), (1, 3)):
        cross(diff, row, column)
    order = diff.argsort()
    for title, picked in (("largest gains", order[:5]), ("largest losses", order[::-1][:5])):
        print(f"\n{title}: " + "; ".join(f"{GRID[i][0]} floors, {GRID[i][1]} cars, {GRID[i][2]}, load "
                                        f"{GRID[i][3]}: {diff[i]:+.1f}%" for i in picked))
    print("\nverdict:", decision)


def patterns(rows):
    """The patterns written down after the search and before the check (PROTOCOL-DCS.md, section 9):
    (name, measured, does it hold?)."""
    prices, rt = table(rows, "RT900")
    wait = table(rows, "R900")[1]                                        # same cap as RT900
    ours, project = prices.index(0.15), prices.index(0.25)
    diff, samples = difference(rt), resampled(rt)
    diff_wait, ride = difference(wait)[:, ours], difference(rt - wait)[:, ours]
    traffic, load = np.array([sc[2] for sc in GRID]), np.array([sc[3] for sc in GRID])
    normal, morning = load <= 1, traffic == "uppeak"

    def mean(pick, high=ours, low=0):
        """Mean difference between two prices over the picked scenarios, with its 95 % interval."""
        lo, hi = np.percentile((samples[:, pick, high] - samples[:, pick, low]).mean(axis=1), [2.5, 97.5])
        return (diff[pick, high] - diff[pick, low]).mean(), lo, hi

    def text(m):
        return f"{m[0]:+.1f}% ({m[1]:+.1f} to {m[2]:+.1f})"

    def grows(column, names):
        steps = [diff[normal & np.array([sc[column] == n for sc in GRID]), ours].mean() for n in names]
        return " ".join(f"{v:+.1f}" for v in steps), all(b < a for a, b in zip(steps, steps[1:]))

    everything = mean(np.full(len(GRID), True))
    yield "1 faster than DCS overall", text(everything), everything[2] < 0
    cells = [diff[(traffic == t) & (load == x), ours].mean() for t in ("lunch", "downpeak") for x in LOADS]
    yield ("2 faster at lunch and in the evening, at every load",
           f"{min(cells):+.1f} to {max(cells):+.1f}%, {(diff[~morning, ours] < 0).sum()} of 240 won", max(cells) < 0)
    low, high = mean(morning & normal), mean(morning & ~normal)
    yield "3a faster in the morning up to load 1.0", text(low), low[2] < 0
    yield "3b slower in the morning above load 1.0", text(high), high[1] > 0
    yield "4a up to load 1.0, the gain grows with the floors", *grows(0, HEIGHTS)
    yield "4b up to load 1.0, the gain grows with the cars", *grows(1, CARS)
    low, high = mean(load <= 0.85, project, ours), mean(morning & ~normal, project, ours)
    yield "5a up to load 0.85, 0.25 is better than 0.15", text(low), low[2] < 0
    yield "5b in the morning above load 1.0, 0.25 is worse than 0.15", text(high), high[1] > 0
    parts = [(diff_wait[normal & (traffic == t)].mean(), ride[normal & (traffic == t)].mean()) for t in TRAFFIC]
    yield ("6 up to load 1.0: a shorter wait and a longer ride, in all traffic",
           "; ".join(f"wait {w:+.1f}%, ride {r:+.1f}%" for w, r in parts), all(w < 0 < r for w, r in parts))
    worst = [GRID[i] for i in diff[:, ours].argsort()[::-1][:5]]
    yield ("7 the 5 largest losses: morning, load 1.3, 6 or 8 cars",
           "; ".join(f"{sc[0]}x{sc[1]} {sc[2]} {sc[3]}" for sc in worst),
           all(sc[1] >= 6 and sc[2:] == ("uppeak", 1.3) for sc in worst))


def report(stage):
    rows = load_rows(stage)
    prices = sorted({r["price"] for r in rows})
    print(f"{len(rows)} runs; problems: {problems(rows, prices) or 'none'}")
    report_prices(rows)
    if stage == "search":
        chosen = choose(*(lambda p, v: (p, difference(v)))(*table(rows, "RT900")))
        print(f"\nchosen load price: {chosen:g}; prices of the check: {check_prices(chosen)}")
        report_price(rows, chosen)
    else:
        for price in prices[1:]:
            report_price(rows, price)
    print("\nPatterns written down before the check")
    for name, measured, holds in patterns(rows):
        print(f"{'holds' if holds else 'DOES NOT HOLD':15}{name}: {measured}")


def run(stage):
    path = results_file(stage)
    if path.exists():
        raise SystemExit(f"{path.name} exists. Each stage is run once (PROTOCOL-DCS.md).")
    prices = PRICES
    if stage == "check":
        searched, values = table(load_rows("search"), "RT900")
        prices = check_prices(choose(searched, difference(values)))
    rows = simulate(stage, prices)
    save(path, rows)
    print(f"{len(rows)} runs saved to {path.name}; problems: {problems(rows, prices) or 'none'}")


def simulate(stage, prices, work=job):
    """All runs of one stage, in the order of the results file."""
    jobs = [(stage, sc, rep, prices) for sc, rep in product(GRID, range(REPS))]
    jobs.sort(key=lambda j: -j[1][0] * j[1][1] * j[1][3])                # slow first
    print(f"{len(jobs) * len(prices)} runs, load prices {prices}", flush=True)
    rows, start = [], time.time()
    with ProcessPoolExecutor(WORKERS) as pool:
        for done, future in enumerate(as_completed([pool.submit(work, j) for j in jobs]), 1):
            rows += future.result()
            if done % (len(jobs) // 20) == 0:
                print(f"{100 * done // len(jobs)} % after {(time.time() - start) / 60:.1f} min", flush=True)
    rows.sort(key=lambda r: (*(r[c] for c in SCENARIO), r["rep"], r["price"]))
    return rows


def verify_published(args):
    """Does load price 0 give the published result of DCS, in every published measure?"""
    b, s, rep, expected = args
    return summarise(FastSim(BUILDINGS[b], arrivals(b, s, rep), T_END, load_price=0.0).run()
                     .passenger_table(), T_END)["all"] == expected


def verify_choice(args):
    """Does core.cpp give the same run as the Python code?"""
    scenario, price = args
    stream = passengers("verify", *scenario, 0)
    a, b = (sim(building(*scenario[:2]), stream, T_END, load_price=price).run() for sim in (OurSim, FastSim))
    same = a.pcar == b.pcar and a.n_alloc == b.n_alloc and all(
        np.array_equal(x, y, equal_nan=True) for x, y in ((a.board_t, b.board_t), (a.alight_t, b.alight_t)))
    return same, a.n_alloc


def verify():
    paper = published()
    jobs = [(b, s, rep, paper[key(b, s, rep, "DCS")]) for (b, s), rep in product(SCENARIOS, range(PAPER_REPS))]
    sample = [((f, c, p, LOADS[(i + i // 6) % 6]), PRICES[i % 8])         # every building and pattern
              for i, (f, c, p) in enumerate(product(HEIGHTS, CARS, TRAFFIC))]
    sample.sort(key=lambda j: -j[0][0] * j[0][1] * j[0][3])
    with ProcessPoolExecutor(WORKERS) as pool:
        choices = pool.map(verify_choice, sample)
        equal = sum(pool.map(verify_published, jobs, chunksize=20))
        choices = list(choices)
    print(f"published DCS results: {equal} of {len(jobs)} runs equal in every measure")
    print(f"C++ against Python in the 20 buildings: {sum(s for s, _ in choices)} of {len(choices)} runs "
          f"equal ({sum(n for _, n in choices):,} choices)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Our method against DCS in 20 buildings (PROTOCOL-DCS.md).")
    parser.add_argument("mode", choices=("verify", "search", "check", "report"))
    parser.add_argument("stage", nargs="?", choices=("search", "check"), default="check")
    args = parser.parse_args()
    if args.mode == "report":
        report(args.stage)
    elif args.mode == "verify":
        verify()
    else:
        run(args.mode)
