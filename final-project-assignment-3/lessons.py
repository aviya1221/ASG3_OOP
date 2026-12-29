"""What the comparison with DCS teaches: one real choice, one building over the hour, and the
regularities that repeat in the scenarios.

    python lessons.py run       two small measurements (about a minute and a half)
    python lessons.py report    all numbers of notes/method-explained.md and of the summary

All of this was looked at after the results were known. It explains them and suggests what to try
next; it is not a test of the methods.
"""
import argparse
import csv
import gzip
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np

import grid
import why
from bench import ROOT, T_END, summarise
from fast import FastSim
from grid import CARS, GRID, HEIGHTS, LOADS, SCENARIO, TRAFFIC, building, difference, passengers, save
from ours import DOWN, UP

WORKERS = 6
EXAMPLE = ((10, 3, "lunch", 0.5), 9, 363)        # scenario, repetition, passenger; building B1
CAR_A, CAR_B = 2, 1                              # the cars that ours and DCS choose for this passenger
QUEUE = (10, 8, "uppeak", 1.3)                   # the largest loss of the check
STEP = 300                                       # seconds between two points of the queue chart
TRIP_GRID = [(f, c, "uppeak", x) for f, c, x in product(HEIGHTS, CARS, (1.0, 1.3))]
KINDS = ("new_trip", "same_floor", "added_floor")
OPENING, TRANSFER = 2, 3                         # door states of liftsim


# ---------------------------------------------------------------- one choice, step by step
class Found(Exception):
    pass


class ExampleSim(why.BothSim):
    """Stops at one passenger and writes down the calculation for each car."""
    wanted = None

    def _alloc_dcs(self, i, exclude=-1):
        if i != self.wanted:
            return super()._alloc_dcs(i, exclude)
        src, dst = self.ao[i], self.ad[i]
        d = UP if dst > src else DOWN
        self.mu, self.example = why.PRICE * why.people_per_car(self), []
        for c in self.cars:
            old, people_at, _ = self._plan(c)
            new, _, load = self._plan(c, (src, d, 1, {dst: 1}, self.size[i]))
            ends = (self._route_end(old, people_at) - self.now,
                    self._route_end(new, {**people_at, ("x", src, d): 1, ("xd", dst): 1}) - self.now)
            delay = {stop: new[stop] - t for stop, t in old.items() if new[stop] > t + 1e-9}
            own, others = new["xd", dst] - self.now, sum(people_at[s] * t for s, t in delay.items())
            self.example.append({
                "car": c.i, "pickup": new["x", src, d] - self.now, "own": own, "others": others,
                "end_before": ends[0], "end_after": ends[1], "longer": ends[1] - ends[0],
                "DCS": own + others, "ours": own + others + self.mu * (ends[1] - ends[0]),
                "stops": [(stop[-1] if stop[0] in ("d", "xd") else stop[1], t - self.now)
                          for stop, t in sorted(new.items(), key=lambda s: s[1])]})
            assert load <= self.cap
        raise Found


def example():
    """(price of one second of route, one line for each car)"""
    scenario, rep, wanted = EXAMPLE
    sim = ExampleSim(building(*scenario[:2]), passengers("why", *scenario, rep), T_END, load_price=why.PRICE)
    sim.wanted = wanted
    try:
        sim.run()
    except Found:
        return sim.mu, sim.example


class OneChoiceSim(FastSim):
    """Our method, but one passenger gets the car that we say. Writes down what the doors do."""
    car = None

    def run(self):
        self.events = []
        return super().run()

    def _open(self, c, sd):
        self.events.append((self.now, c.i, f"opens on floor {c.floor}, {c.load} inside"))
        super()._open(c, sd)

    def _start_move(self, c, d, n):
        self.events.append((self.now, c.i, f"leaves floor {c.floor}, {c.load} inside"))
        super()._start_move(c, d, n)

    def _choose(self, i, exclude):
        return self.cars[self.car] if i == EXAMPLE[2] and exclude < 0 else super()._choose(i, exclude)


def both_runs():
    """The same run twice. Only the car of the example's passenger differs: car B, the choice of DCS,
    or car A, our choice."""
    scenario, rep, _ = EXAMPLE
    stream, runs = passengers("why", *scenario, rep), []
    for car in (CAR_B, CAR_A):
        sim = OneChoiceSim(building(*scenario[:2]), stream, T_END, load_price=why.PRICE)
        sim.car = car
        runs.append(sim.run())
    return runs


def events(sim, until=65):
    """What cars A and B do after the call of the example's passenger: (second, car, what)"""
    start = sim.at[EXAMPLE[2]]
    return [(t - start, "A" if c == CAR_A else "B", what) for t, c, what in sim.events
            if 0 <= t - start < until and c in (CAR_A, CAR_B)]


def story():
    """One line for each passenger whose time changes between the two runs."""
    first, runs = EXAMPLE[2], both_runs()
    call, board, alight = np.array(runs[0].at), *(np.array([getattr(s, k) for s in runs]) for k in ("board_t", "alight_t"))
    return [{"passenger": int(i), "call": call[i] - call[first], "from": runs[0].ao[i], "to": runs[0].ad[i],
             "wait_B": board[0, i] - call[i], "wait_A": board[1, i] - call[i],
             "total_B": alight[0, i] - call[i], "total_A": alight[1, i] - call[i]}
            for i in np.flatnonzero(np.abs(alight[1] - alight[0]) > 1e-6)]


# ---------------------------------------------------------------- one building over the hour
class TripLogSim(why.RuleSim):
    def run(self):
        self.trip_log = []
        return super().run()

    def _start_move(self, c, d, n):
        if c.floor == 0 and c.load:
            self.trip_log.append((self.now, sum(1 for people in c.ndest if people)))
        super()._start_move(c, d, n)


def queue_job(rep):
    """The same runs as in why.py, but with the state every five minutes."""
    b, stream, rows = building(*QUEUE[:2]), passengers("why", *QUEUE, rep), []
    for name, rule in why.RULES.items():
        sim = TripLogSim(b, stream, T_END, load_price=0.0)
        sim.rule = rule
        sim.run()
        rt = summarise(sim.passenger_table(), T_END)["all"]["RT900"]
        at, board, alight = map(np.array, (sim.at, sim.board_t, sim.alight_t))
        for t in range(0, 3601, STEP):
            here = at <= t
            trips = [floors for when, floors in sim.trip_log if t - STEP <= when < t]
            rows.append({"rule": name, "rep": rep, "second": t, "waiting": int((here & ~(board <= t)).sum()),
                         "mu": rule((here & ~(alight <= t)).sum() / b.cars, b.cap),
                         "trips": len(trips), "trip_floors": sum(trips), "RT900": rt})
    return rows


# ---------------------------------------------------------------- new trip, or a place in an old one?
class TripSim(why.BothSim):
    """For passengers in the lobby: what kind of car does each method choose?"""

    def run(self):
        self.kinds, self.lobby = [], 0
        return super().run()

    def _kind(self, c, floor):
        """0: no trip from the lobby is planned for this car. 1: one is, and it stops at the
        passenger's floor. 2: one is, and the passenger adds a floor to it."""
        floors = {self.ad[p] for p in c.pick.get((0, UP), ())}
        if c.floor == 0 and c.status in (OPENING, TRANSFER) and c.serve == UP:
            floors |= {f for f, people in enumerate(c.ndest) if people}
        return 0 if not floors else 1 if floor in floors else 2

    def _alloc_dcs(self, i, exclude=-1):
        before, kinds = len(self.pairs), [self._kind(c, self.ad[i]) for c in self.cars]
        chosen = super()._alloc_dcs(i, exclude)
        if len(self.pairs) > before and self.ao[i] == 0:
            self.lobby += 1
            if self.pairs[-1]:
                self.kinds.append([kinds[option["car"].i] for option in self.pairs[-1]])
        return chosen


def trips_job(scenario):
    sim = TripSim(building(*scenario[:2]), passengers("why", *scenario, 0), T_END, load_price=why.PRICE).run()
    kinds = np.array(sim.kinds)
    return dict(zip(SCENARIO, scenario)) | {"lobby": sim.lobby, "differ": len(kinds)} | {
        f"{name}_{method}": int((kinds[:, m] == k).sum())
        for m, method in enumerate(("DCS", "ours")) for k, name in enumerate(KINDS)}


# ---------------------------------------------------------------- files
def results_file(name):
    return ROOT / "results" / f"lessons-{name}.csv.gz"


def load_rows(name):
    with gzip.open(results_file(name), "rt", encoding="utf-8") as fh:
        return [{k: v if k in ("pattern", "rule") else float(v) for k, v in r.items()} for r in csv.DictReader(fh)]


def queue_table(rows, column):
    """values[rule, moment], mean over the repetitions"""
    return np.array([[np.mean([r[column] for r in rows if (r["rule"], r["second"]) == (name, t)])
                      for t in range(0, 3601, STEP)] for name in why.RULES])


def trip_shares(rows, load):
    """Percent of the choices in which the methods differ, [method, kind], mean of the 20 buildings"""
    return np.array([[100 * np.mean([r[f"{k}_{m}"] / r["differ"] for r in rows if r["load"] == load])
                      for k in KINDS] for m in ("DCS", "ours")])


# ---------------------------------------------------------------- what repeats
GROUPS = {"nothing (one price for all)": lambda sc: 0, "the building": lambda sc: sc[:2],
          "the load": lambda sc: sc[3], "the traffic": lambda sc: sc[2],
          "the traffic and the load": lambda sc: sc[2:], "everything": lambda sc: sc}


def knowledge(values, draws=50, seed=1):
    """If the best price were chosen for each group of scenarios: (mean difference against DCS, largest
    loss, scenarios won). The price is chosen on one half of the repetitions and measured on the other."""
    rng, found = np.random.default_rng(seed), {name: [] for name in GROUPS}
    half = values.shape[1] // 2
    for _ in range(draws):
        order = rng.permutation(values.shape[1])
        choose, measure = difference(values[:, order[:half]]), difference(values[:, order[half:]])
        for name, group in GROUPS.items():
            keys = [group(sc) for sc in GRID]
            got = np.empty(len(GRID))
            for key in set(keys):
                here = np.array([k == key for k in keys])
                got[here] = measure[here, choose[here].mean(axis=0).argmin()]
            found[name].append((got.mean(), got.max(), (got < 0).sum()))
    return {name: np.mean(v, axis=0) for name, v in found.items()}


def best_price():
    """For each kind of traffic and load: (best load price, the price of one second that it gives).
    The people in the building come from Little's law: arrivals per second * time in the system."""
    rows = grid.load_rows("search")
    prices, rt = grid.table(rows, "RT900")
    n = grid.table(rows, "n")[1].mean(axis=1)
    diff, cars = difference(rt), np.array([sc[1] for sc in GRID])[:, None]
    mu = np.array(prices) * n / 3300 * rt.mean(axis=1) / cars
    out = {}
    for t, x in product(TRAFFIC, LOADS):
        here = [sc[2:] == (t, x) for sc in GRID]
        k = diff[here].mean(axis=0).argmin()
        out[t, x] = prices[k], np.median(mu[here, k])
    return out


def dcs_in_the_rush():
    """New passengers: our method, but DCS (load price 0) in the morning above load 1.0. Known before
    each run, so this is what a timetable could reach if it switched at the right hour.
    Returns (mean difference against DCS, scenarios faster, slower, largest loss)."""
    prices, rt = grid.table(grid.load_rows("check"), "RT900")
    rush = np.array([sc[2] == "uppeak" and sc[3] > 1 for sc in GRID])
    diff = np.where(rush, 0.0, difference(rt)[:, prices.index(why.PRICE)])
    return diff.mean(), (diff < 0).sum(), (diff > 0).sum(), diff.max()


def by_state():
    """Morning, new passengers: our loss against how full DCS itself is, that is its RT900 divided by
    its RT900 at load 0.5 in the same building. Lines: (from, to, scenarios, lost, mean difference)."""
    prices, rt = grid.table(grid.load_rows("check"), "RT900")
    diff = difference(rt)[:, prices.index(why.PRICE)].reshape(20, len(TRAFFIC), len(LOADS))[:, 0]
    dcs = rt.mean(axis=1)[:, 0].reshape(20, len(TRAFFIC), len(LOADS))[:, 0]
    ratio = dcs / dcs[:, :1]
    for low, high in ((1, 1.5), (1.5, 2), (2, 5), (5, np.inf)):
        here = (ratio >= low) & (ratio < high)
        yield low, high, here.sum(), (diff[here] > 0).sum(), diff[here].mean()


def report():
    mu, cars = example()
    print(f"One choice: {EXAMPLE}, one second of route costs {mu:.2f}")
    for c in cars:
        print("  ", {k: round(float(v), 1) for k, v in c.items() if k != "stops"},
              "stops", [(f, round(float(t), 1)) for f, t in c["stops"]])
    for sim, name in zip(both_runs(), ("DCS sends car B", "ours uses car A")):
        print(f"What happens if {name}:")
        for t, c, what in events(sim):
            print(f"   {t:5.1f} s  car {c} {what}")
    people = story()
    print("Everybody whose time changes, if this passenger gets car B (DCS) or car A (ours):")
    for p in people:
        print(f"   calls at {p['call']:+6.1f} s, {p['from']} -> {p['to']}: wait {p['wait_B']:.1f} or {p['wait_A']:.1f}, "
              f"to the target {p['total_B']:.1f} or {p['total_A']:.1f}")
    print(f"   all together: {sum(p['total_A'] - p['total_B'] for p in people):+.1f} s with car A")

    rows = load_rows("queue")
    print(f"\nOne building over the hour: {QUEUE}, mean of 10 runs, every {STEP} s")
    for column in ("waiting", "mu", "trips", "trip_floors"):
        for name, values in zip(why.RULES, queue_table(rows, column)):
            print(f"{column:12}{name:9}" + "".join(f"{v:7.1f}" for v in values))

    rows = load_rows("trips")
    print("\nPassengers in the lobby, morning: what the chosen car is, where the methods differ (%)")
    for load in (1.0, 1.3):
        differ = 100 * np.mean([r["differ"] / r["lobby"] for r in rows if r["load"] == load])
        for name, share in zip(("DCS", "ours"), trip_shares(rows, load)):
            print(f"load {load:g} (differ {differ:.0f} %) {name:5}" + ", ".join(f"{k} {v:.0f}" for k, v in zip(KINDS, share)))
        more = sum(r["added_floor_ours"] > r["added_floor_DCS"] for r in rows if r["load"] == load)
        print(f"         ours adds a floor more often in {more} of 20 buildings")

    prices, rt = grid.table(grid.load_rows("search"), "RT900")
    diff = difference(rt)
    print("\nSearch passengers, 360 scenarios\nprice   faster than DCS   mean    largest loss")
    for k, p in list(enumerate(prices))[1:]:
        print(f"{p:<8g}{(diff[:, k] < 0).sum():>8}{diff[:, k].mean():+14.1f}{diff[:, k].max():+12.1f}")
    print(f"some price is faster than DCS in {(diff.min(axis=1) < 0).sum()}")
    best = diff.argmin(axis=1).reshape(20, len(TRAFFIC), len(LOADS))
    print(f"the best price at load 1.3 is below that at 0.5 in {(best[..., -1] < best[..., 0]).sum()} of 60")
    print("\nBest load price, and the price of one second that it gives")
    found = best_price()
    for t in TRAFFIC:
        print(f"{t:10}" + "".join(f"{f'{found[t, x][0]:g} -> {found[t, x][1]:.1f}':>14}" for x in LOADS))
    print("\nIf the price were chosen by      mean    largest loss    won")
    for name, (mean, worst, won) in knowledge(rt).items():
        print(f"{name:28}{mean:+9.1f}{worst:+12.1f}{won:11.0f}")

    prices, rt = grid.table(grid.load_rows("check"), "RT900")
    wait = grid.table(grid.load_rows("check"), "R900")[1].mean(axis=1)
    k, ride = prices.index(why.PRICE), rt.mean(axis=1) - wait
    low = np.array([sc[3] <= 1 for sc in GRID])
    print(f"\nNew passengers, price {why.PRICE}, up to load 1.0: shorter wait in {(wait[:, k] < wait[:, 0])[low].sum()}, "
          f"longer ride in {(ride[:, k] > ride[:, 0])[low].sum()} of {low.sum()}")
    print("Morning, by how full DCS is (its time / its time at load 0.5)")
    for low, high, count, lost, mean in by_state():
        print(f"   {low:g} to {high:g}: {count} scenarios, {lost} lost, mean {mean:+.1f} %")
    mean, faster, slower, worst = dcs_in_the_rush()
    print(f"With DCS in the morning above load 1.0 and ours otherwise: mean {mean:+.1f} %, faster in {faster}, "
          f"slower in {slower}, largest loss {worst:+.1f} %")


def run():
    if results_file("queue").exists() or results_file("trips").exists():
        raise SystemExit("The results exist. The measurements are made once.")
    slow_first = sorted(TRIP_GRID, key=lambda sc: -sc[0] * sc[1])
    with ProcessPoolExecutor(WORKERS) as pool:
        queue, trips = pool.map(queue_job, range(why.REPS)), pool.map(trips_job, slow_first)
        save(results_file("queue"), [r for part in queue for r in part])
        save(results_file("trips"), sorted(trips, key=lambda r: TRIP_GRID.index(tuple(r[k] for k in SCENARIO))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="What the comparison with DCS teaches.")
    parser.add_argument("mode", choices=("run", "report"))
    if parser.parse_args().mode == "run":
        run()
    else:
        report()
