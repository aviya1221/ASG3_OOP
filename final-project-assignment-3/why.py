"""Why is our method faster than DCS, and why does it lose in overloaded morning traffic?

    python why.py run       two measurements on new passengers (about 12 minutes)
    python why.py report    the tables, and the predictions of PROTOCOL-DCS.md, section 11

1. rules     The price of one second of extra route time is mu = load price * people / cars, so it
             grows with the queue. Here it also gets an upper limit, or one constant value. If the
             growth is what causes the loss, the limit must remove the loss.
2. choices   Every choice of a car is made by both methods in the same situation. Where they
             disagree, we compare the two chosen cars.

This explains results that we had already seen; it is not a second test of the methods.
"""
import argparse
import csv
import gzip
import time
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np

from bench import ROOT, T_END, summarise
from grid import (CARS, GRID, HEIGHTS, LOADS, SCENARIO, TRAFFIC, CountedSim, building, difference,
                  passengers, resampled, save)
from ours import DOWN, UP, OurSim

WORKERS = 6
START, END = 300, 3600
PRICE = 0.15                                    # our method, chosen in the search
REPS = 10
# rule(people per car, places in a car) = mu
RULES = {"DCS": lambda people, places: 0.0,
         "ours": lambda people, places: PRICE * people,
         "limited": lambda people, places: PRICE * min(people, places / 2)}
CONSTANTS = {f"mu {m:g}": (lambda people, places, m=m: m) for m in (0.5, 1, 2, 4, 8)}
OVERLOAD = [sc for sc in GRID if sc[2:] == ("uppeak", 1.3)]                 # for the constant values
CHOICE_LOADS = (0.7, 1.0, 1.3)
CHOICE_GRID = list(product(HEIGHTS, CARS, TRAFFIC, CHOICE_LOADS))
COMPARED = ("pickup", "own", "others", "longer")


def people_per_car(sim):
    return sum(c.load + sum(map(len, c.pick.values())) for c in sim.cars) / len(sim.cars)


class RuleSim(CountedSim):
    """Our method with another rule for mu. core.cpp calculates mu = load price * people / cars, so
    it gets the load price that gives the wanted mu. (With nobody in the building mu stays 0.)"""
    rule = None

    def run(self):
        self.mu_log = []
        return super().run()

    def _choose(self, i, exclude):
        people = people_per_car(self)
        mu = self.rule(people, self.cap)
        if START <= self.now < END:
            self.mu_log.append(mu)
        self.load_price = mu / people if people else 0.0
        return super()._choose(i, exclude)


def rules_job(args):
    scenario, rep = args
    stream, rows = passengers("why", *scenario, rep), []
    for name, rule in (RULES | (CONSTANTS if scenario in OVERLOAD else {})).items():
        sim = RuleSim(building(*scenario[:2]), stream, T_END, load_price=0.0)
        sim.rule = rule
        sim.run()
        res = summarise(sim.passenger_table(), T_END)["all"]
        board, alight = np.array(sim.board_t), np.array(sim.alight_t)
        rows.append(dict(zip(SCENARIO, scenario)) | {
            "rule": name, "rep": rep, "n": res["n"], "RT900": res["RT900"], "R900": res["R900"],
            "R600": res["R600"], "mu": np.mean(sim.mu_log),
            "delivered": int(((alight >= START) & (alight < END)).sum()),
            "waiting": int(((sim.at < END) & ~(board < END)).sum()), **sim.count})
    return rows


class BothSim(OurSim):
    """Follows one method and writes down what the other one would choose in the same situation."""

    def run(self):
        self.pairs, self.work = [], []
        return super().run()

    def _alloc_dcs(self, i, exclude=-1):
        src, dst = self.ao[i], self.ad[i]
        d = UP if dst > src else DOWN
        mu = PRICE * people_per_car(self)
        options, work = [], []
        for c in self.cars:
            if c.i == exclude and len(self.cars) > 1:
                continue
            old, people_at, _ = self._plan(c)
            new, _, load = self._plan(c, (src, d, 1, {dst: 1}, self.size[i]))
            pickup = new.get(("x", src, d), self.now + 1e4)
            own = new.get(("xd", dst), pickup + 1e4) - self.now
            others = 0.0
            for stop, t_old in old.items():
                t_new = new.get(stop, t_old)
                if t_new > t_old:
                    others += people_at[stop] * (t_new - t_old)
            end = self._route_end(old, people_at)
            work.append(end - self.now)
            options.append({
                "car": c, "load": load, "pickup": pickup - self.now, "own": own, "others": others,
                "longer": self._route_end(new, {**people_at, ("x", src, d): 1, ("xd", dst): 1}) - end,
                "stops": len(set(new.values())) - len(set(old.values())),
                "DCS": own + others + (600.0 if load is None or load > self.cap else 0.0) + 1e-6 * c.i})
        dcs = min(options, key=lambda o: o["DCS"])
        ours = min(options, key=lambda o: o["DCS"] + mu * o["longer"])
        if START <= self.now < END and exclude < 0:
            self.work.append(np.mean(work))
            self.pairs.append((dcs, ours) if dcs is not ours else None)
        chosen = ours if self.load_price else dcs
        return chosen["car"], chosen["load"]


def choices_job(args):
    """work: seconds until a car finishes its present route, when a new passenger calls.
    The other columns: ours minus DCS, mean over the choices in which the two differ."""
    scenario, follows = args
    sim = BothSim(building(*scenario[:2]), passengers("why", *scenario, 0), T_END,
                  load_price=PRICE if follows == "ours" else 0.0).run()
    differ = [p for p in sim.pairs if p]
    return dict(zip(SCENARIO, scenario)) | {
        "follows": follows, "choices": len(sim.pairs), "differ": len(differ), "work": np.mean(sim.work),
        **{k: np.mean([ours[k] - dcs[k] for dcs, ours in differ]) for k in COMPARED},
        "stops_DCS": np.mean([dcs["stops"] for dcs, _ in differ]),
        "stops_ours": np.mean([ours["stops"] for _, ours in differ])}


def results_file(name):
    return ROOT / "results" / f"why-{name}.csv.gz"


def load_rows(name):
    words = ("pattern", "rule", "follows")
    with gzip.open(results_file(name), "rt", encoding="utf-8") as fh:
        return [{k: v if k in words else float(v) for k, v in r.items()} for r in csv.DictReader(fh)]


def table(rows, column, names, scenarios=GRID):
    """values[scenario, repetition, rule]"""
    value = {(*(r[c] for c in SCENARIO), r["rep"], r["rule"]): r[column] for r in rows}
    reps = sorted({r["rep"] for r in rows})
    return np.array([[[value[(*sc, rep, n)] for n in names] for rep in reps] for sc in scenarios])


def interval(samples):
    return np.percentile(samples, [2.5, 97.5])


def group(choices, pattern, load, follows, column):
    """Mean over the 20 buildings."""
    return np.mean([r[column] for r in choices if (r["pattern"], r["load"], r["follows"]) == (pattern, load, follows)])


def predictions(rows, choices):
    """(name, measured, did it hold?) for section 11 of PROTOCOL-DCS.md."""
    names = list(RULES)
    rt = table(rows, "RT900", names)
    diff, samples = difference(rt), resampled(rt)
    traffic, loads = np.array([sc[2] for sc in GRID]), np.array([sc[3] for sc in GRID])
    morning, over = traffic == "uppeak", loads > 1

    def mean(pick, a, b=0):
        return (diff[pick, a] - diff[pick, b]).mean(), *interval((samples[:, pick, a] - samples[:, pick, b]).mean(axis=1))

    def text(m):
        return f"{m[0]:+.1f} ({m[1]:+.1f} to {m[2]:+.1f})"

    ours, limited = mean(morning & over, 1), mean(morning & over, 2)
    yield ("1 morning above load 1.0: ours is slower than DCS, with the limit it is not",
           f"ours {text(ours)} %, limited {text(limited)} %", ours[1] > 0 > limited[0])
    change = [mean((traffic == t) & ~over, 2, 1) for t in TRAFFIC]
    yield ("2 up to load 1.0 the limit changes less than 1 point",
           ", ".join(map(text, change)), all(abs(c[0]) < 1 for c in change))
    cost = mean(~morning & over, 2, 1)
    yield "3 lunch and evening above load 1.0: the limit costs time", text(cost) + " points", cost[1] > 0

    with_constants = ["DCS", *CONSTANTS]
    rt = table(rows, "RT900", with_constants, OVERLOAD)
    constant, samples = difference(rt).mean(axis=0), resampled(rt).mean(axis=1)
    yield ("4 morning, load 1.3, constant mu: 0.5 is faster than DCS, 4 and 8 are slower",
           ", ".join(f"{n}: {v:+.1f} %" for n, v in zip(with_constants[1:], constant[1:])),
           interval(samples[:, 1])[1] < 0 and all(interval(samples[:, k])[0] > 0 for k in (4, 5)))
    floors = (table(rows, "trip_floors", names).mean(axis=1)
              / table(rows, "trips", names).mean(axis=1))[morning & over].mean(axis=0)
    yield ("5 morning above load 1.0, target floors per departure: DCS < limited < ours",
           f"{floors[0]:.2f}, {floors[2]:.2f}, {floors[1]:.2f}", floors[0] < floors[2] < floors[1])

    cells = list(product(TRAFFIC, CHOICE_LOADS))
    change = {k: [group(choices, *cell, "ours", k) for cell in cells] for k in ("pickup", "longer", "others")}
    change["stops"] = [group(choices, *cell, "ours", "stops_ours") - group(choices, *cell, "ours", "stops_DCS")
                       for cell in cells]
    yield ("6 where the methods differ, ours: earlier pickup, fewer new stops, shorter route, more delay to others",
           ", ".join(f"{k} {min(v):+.1f} to {max(v):+.1f}" for k, v in change.items()),
           max(change["pickup"] + change["stops"] + change["longer"]) < 0 < min(change["others"]))
    work = [[group(choices, *cell, m, "work") for m in ("DCS", "ours")] for cell in cells]
    yield ("7 with ours the cars have less work left at a new call, except in the morning at load 1.3",
           "; ".join(f"{t} {x:g}: {a:.0f} and {b:.0f}" for (t, x), (a, b) in zip(cells, work)),
           all((b < a) != (cell == ("uppeak", 1.3)) for cell, (a, b) in zip(cells, work)))


def report_rules(rows):
    for column in ("RT900", "R600"):
        diff = difference(table(rows, column, list(RULES)))
        print(f"\nMean difference against DCS in {column}, %, {REPS} repetitions: ours / with the limit")
        print(" " * 10 + "".join(f"{x:>16g}" for x in LOADS))
        for t in TRAFFIC:
            cells = [diff[[sc[2:] == (t, x) for sc in GRID]].mean(axis=0) for x in LOADS]
            print(f"{t:10}" + "".join(f"{f'{c[1]:+.1f} / {c[2]:+.1f}':>16}" for c in cells))
    diff = difference(table(rows, "RT900", list(RULES)))
    for k, name in ((1, "ours"), (2, "limited")):
        worst = diff[:, k].argmax()
        print(f"{name}: mean {diff[:, k].mean():+.2f} %, won {(diff[:, k] < 0).sum()} of {len(GRID)}, "
              f"largest loss {diff[worst, k]:+.1f} % {GRID[worst]}")
    for load, names in ((1.15, list(RULES)), (1.3, [*RULES, *CONSTANTS])):
        scenarios = [sc for sc in GRID if sc[2:] == ("uppeak", load)]
        mean = {c: table(rows, c, names, scenarios).mean(axis=1) for c in
                ("RT900", "mu", "delivered", "waiting", "trips", "trip_people", "trip_floors")}
        change = {c: difference(table(rows, c, names, scenarios)).mean(axis=0) for c in ("RT900", "trips", "delivered")}
        print(f"\n{f'morning, load {load:g}':20}{'RT900 (%)':>10}{'mu':>8}{'people/trip':>13}{'floors/trip':>13}"
              f"{'trips (%)':>11}{'delivered (%)':>15}{'waiting at 3600 s':>19}")
        for k, n in enumerate(names):
            print(f"{n:20}{change['RT900'][k]:+10.1f}{mean['mu'][:, k].mean():8.2f}"
                  f"{(mean['trip_people'] / mean['trips'])[:, k].mean():13.2f}"
                  f"{(mean['trip_floors'] / mean['trips'])[:, k].mean():13.2f}{change['trips'][k]:+11.1f}"
                  f"{change['delivered'][k]:+15.1f}{mean['waiting'][:, k].mean():19.0f}")


def report_choices(choices):
    print("\nChoices in which the methods differ, ours minus DCS in the same situation (seconds)")
    print(f"{'':16}{'differ %':>9}" + "".join(f"{k:>8}" for k in COMPARED)
          + f"{'new stops DCS, ours':>21}{'work left DCS, ours':>21}")
    for t, x in product(TRAFFIC, CHOICE_LOADS):
        m = {k: group(choices, t, x, "ours", k) for k in (*COMPARED, "stops_DCS", "stops_ours", "work")}
        share = group(choices, t, x, "ours", "differ") / group(choices, t, x, "ours", "choices")
        print(f"{t:10}{x:<6g}{100 * share:9.1f}" + "".join(f"{m[k]:+8.1f}" for k in COMPARED)
              + f"{m['stops_DCS']:14.2f}{m['stops_ours']:7.2f}{group(choices, t, x, 'DCS', 'work'):14.0f}{m['work']:7.0f}")


def report():
    rows, choices = load_rows("rules"), load_rows("choices")
    print(f"{len(rows)} runs with rules, {len(choices)} runs with both choices")
    report_rules(rows)
    report_choices(choices)
    print("\nPredictions written down before the run")
    for name, measured, holds in predictions(rows, choices):
        print(f"{'holds' if holds else 'DOES NOT HOLD':15}{name}: {measured}")


def run():
    work = {"rules": (rules_job, list(product(GRID, range(REPS)))),
            "choices": (choices_job, list(product(CHOICE_GRID, ("DCS", "ours"))))}
    for name in work:
        if results_file(name).exists():
            raise SystemExit(f"{results_file(name).name} exists. The measurements are made once.")
    start = time.time()
    with ProcessPoolExecutor(WORKERS) as pool:
        for name, (job, todo) in work.items():
            slow_first = sorted(todo, key=lambda j: -j[0][0] * j[0][1] * j[0][3])
            done = dict(zip(slow_first, pool.map(job, slow_first)))
            rows = [done[j] for j in todo]
            save(results_file(name), rows if name == "choices" else [r for part in rows for r in part])
            print(f"{name}: {len(todo)} jobs, {(time.time() - start) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Why our method wins and loses against DCS.")
    parser.add_argument("mode", choices=("run", "report"))
    if parser.parse_args().mode == "run":
        run()
    else:
        report()
