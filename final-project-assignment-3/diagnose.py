"""Why does our method lose in heavy up-peak? Measurements from inside the official runs.

    python diagnose.py run       repeat the official runs with a log of every lobby departure
    python diagnose.py report    print the tables from the saved measurements

This changes no setting and no result: every repeated run must give the values already in
results/official.csv. It was written after the results were seen, so it explains them; it is
not a second test of the methods.

One round trip = from one lobby departure of a car to its next one. Measured per run, over the
trips that leave the lobby between 300 s and 3600 s:
  departures   lobby departures of all cars per 5 minutes
  up_people    people who board in the lobby, per departure
  up_stops     different target floors of these people, per departure
  mixing       up_stops / the stops expected if these people were chosen at random.
               1 = no grouping by floor at all; the lower, the better the grouping
  cycle        seconds from departure to departure
  carried      people taken from the lobby per 5 minutes
  arriving     people who come to the lobby per 5 minutes
  down_people, down_stops    the same for people who go down to the lobby
  lobby_queue  people waiting in the lobby at 3600 s
  all_full     share of our choices in which every car was expected to be full
  left_behind  passengers who found their car full and got another choice, percent
  zone_low, zone_high    RT900 of the zone (of Zoning) with the lowest and the highest value
"""
import argparse
from collections import defaultdict

import numpy as np

import official
from bench import BUILDINGS, ROOT, SCEN, T_END, arrivals
from ours import OurSim
from pilot import load_rows, measure, save
from zoning import ZoningSim, find_zones

FILE = ROOT / "results" / "official-diagnosis.csv"
START, END = 300, 3600


def logged(base):
    class Logged(base):
        """The same method; it only writes down each choice."""
        def _alloc_dcs(self, i, exclude=-1):
            car, load = super()._alloc_dcs(i, exclude)
            self.choices.append((self.now, exclude, load is None or load > self.cap))
            return car, load
    return Logged


def simulate(b, s, rep, method):
    stream = arrivals(b, s, rep)
    if method == "ours":
        sim = logged(OurSim)(BUILDINGS[b], stream, T_END, load_price=official.LOAD_PRICE,
                             log_trips=True, debug=True)
    else:
        sim = logged(ZoningSim)(BUILDINGS[b], stream, T_END, SCEN[s][1], official.BETWEEN_ZONES,
                                log_trips=True, debug=True)
    sim.choices = []
    return sim


def trips(sim):
    """One dictionary per round trip that leaves the lobby in the measured time."""
    departures = defaultdict(list)
    for car, t, _ in sim.trips:
        departures[car].append(t)
    boarded = defaultdict(list)
    for t, car, floor, _, person, _ in sim.blog:
        boarded[car].append((t, floor, person))
    out = []
    for car, times in departures.items():
        t_board = np.array([x[0] for x in boarded[car]])
        for k, (leave, back) in enumerate(zip(times, times[1:])):
            if not START <= leave < END:
                continue
            before = times[k - 1] if k else -1.0
            up = [sim.ad[p] for _, f, p in boarded[car][slice(*np.searchsorted(t_board, (before, leave)))]
                  if f == 0]
            down = [f for _, f, p in boarded[car][slice(*np.searchsorted(t_board, (leave, back)))]
                    if f and sim.ad[p] == 0]
            out.append({"cycle": back - leave, "up_people": len(up), "up_stops": len(set(up)),
                        "down_people": len(down), "down_stops": len(set(down))})
    return out


def job(args):
    b, s, rep, method = args
    building, pattern = BUILDINGS[b], SCEN[s][1]
    sim = simulate(*args)
    row = measure(b, s, rep, method, sim)
    n = building.floors
    all_trips = trips(sim)
    column = {k: np.array([t[k] for t in all_trips], float) for k in all_trips[0]}
    random_stops = n * (1 - (1 - 1 / n) ** column["up_people"])

    t, o, d = sim.at, np.array(sim.ao), np.array(sim.ad)
    board, alight = np.array(sim.board_t), np.array(sim.alight_t)
    window = (t >= START) & (t < END)
    five_minutes = (END - START) / 300
    from_lobby = o == 0
    ride = np.where(np.isfinite(alight), alight - t, 900).clip(max=900)
    floor = np.maximum(o, d)
    zones = [ride[window & ((o == 0) | (d == 0)) & (floor >= first) & (floor <= last)].mean()
             for first, last in find_zones(building, pattern)]
    lobby_board = np.array([x[0] for x in sim.blog if x[2] == 0])
    choices = [(e, full) for now, e, full in sim.choices if START <= now < END]
    first_choices = [full for e, full in choices if e < 0]
    row |= {"departures": sum(START <= x[1] < END for x in sim.trips) / five_minutes,
            **{k: v.mean() for k, v in column.items()},
            "mixing": column["up_stops"].sum() / random_stops.sum(),
            "carried": ((lobby_board >= START) & (lobby_board < END)).sum() / five_minutes,
            "arriving": (window & from_lobby).sum() / five_minutes,
            "lobby_queue": (from_lobby & (t < END) & ~(board <= END)).sum(),
            "all_full": 100 * np.mean(first_choices) if method == "ours" else np.nan,
            "left_behind": 100 * (len(choices) - len(first_choices)) / len(first_choices),
            "zone_low": min(zones), "zone_high": max(zones)}
    return row


def same_as_official(rows):
    saved = {(r["building"], r["pattern"], r["load"], r["rep"], r["method"]): r
             for r in load_rows(official.RESULTS)}
    return sum(all(r[c] == saved[r["building"], r["pattern"], r["load"], r["rep"], r["method"]][c]
                   for c in ("n", "RT900", "R600", "over_900")) for r in rows)


def report(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["pattern"], r["building"], r["load"], r["method"]].append(r)
    columns = [("RT900", 1), ("departures", 1), ("cycle", 0), ("up_people", 1), ("up_stops", 1), ("mixing", 2),
               ("arriving", 0), ("carried", 0), ("lobby_queue", 0), ("all_full", 0), ("left_behind", 0),
               ("down_people", 1), ("down_stops", 1), ("zone_low", 0), ("zone_high", 0)]
    for pattern in ("uppeak", "downpeak"):
        print(f"\n{pattern}\n{'':16}" + "".join(f"{c:>12}" for c, _ in columns))
        for key in sorted(k for k in groups if k[0] == pattern):
            print(f"{key[1]} {key[2]:<5}{key[3]:8}" + "".join(
                f"{np.mean([r[c] for r in groups[key]]):12.{digits}f}" for c, digits in columns))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Measurements from inside the official runs.")
    parser.add_argument("mode", choices=("run", "report"))
    if parser.parse_args().mode == "run":
        from concurrent.futures import ProcessPoolExecutor
        from itertools import product
        jobs = [(b, s, rep, m) for (b, s), rep, m in
                product(official.PEAK_SCENARIOS, range(official.REPS["run"]), official.METHODS)]
        slow_first = sorted(jobs, key=lambda j: (j[3] == "ours", SCEN[j[1]][2] * BUILDINGS[j[0]].floors),
                            reverse=True)
        with ProcessPoolExecutor(official.WORKERS) as pool:
            done = dict(zip(slow_first, pool.map(job, slow_first)))
        rows = [done[j] for j in jobs]
        print(f"{same_as_official(rows)} of {len(rows)} runs equal the official results exactly")
        save(FILE, rows)
    else:
        report(load_rows(FILE))
