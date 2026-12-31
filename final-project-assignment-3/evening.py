"""Why does our method not lose in an overloaded evening, as it does in an overloaded morning?
An explanation of results that we had already seen. See PROTOCOL-DCS.md, section 14.

    python evening.py run       about 2 minutes
    python evening.py report

In the morning a trip starts in the lobby and lets people out on many floors. In the evening it
collects people on many floors and ends in the lobby. For every trip above load 1.0 we count the
people, the stops on the other floors, and whether the car was full. The passengers are those of
why.py (4004), so nothing of the check is used again.
"""
import argparse
import csv
import gzip
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from bench import ROOT, T_END, summarise
from grid import GRID, SCENARIO, CountedSim, building, passengers, save

WORKERS = 6
START, END = 300, 3600
PRICES = (0.0, 0.15)
REPS = 10
BUSY = [sc for sc in GRID if sc[2] != "lunch" and sc[3] > 1]
FILE = ROOT / "results" / "evening.csv.gz"


class TripsSim(CountedSim):
    """Writes down every trip: (most people in the car, stops on the floors above the lobby)."""

    def run(self):
        self.up, self.down, self.stops = [], [], {}
        return super().run()

    def _start_move(self, c, d, n):
        if c.load and START <= self.now < END:
            if c.floor == 0:
                self.up.append((c.load, sum(1 for people in c.ndest if people)))
            elif d < 0:
                self.stops.setdefault(id(c), []).append((c.floor, c.load))
        super()._start_move(c, d, n)

    def _open(self, c, sd):
        if c.floor == 0 and (trip := self.stops.pop(id(c), None)):
            self.down.append((max(load for _, load in trip), len({floor for floor, _ in trip})))
        super()._open(c, sd)


def job(args):
    scenario, rep = args
    stream, rows = passengers("why", *scenario, rep), []
    for price in PRICES:
        sim = TripsSim(building(*scenario[:2]), stream, T_END, load_price=price).run()
        trips = np.array(sim.up if scenario[2] == "uppeak" else sim.down)
        rows.append(dict(zip(SCENARIO, scenario)) | {
            "price": price, "rep": rep, "RT900": summarise(sim.passenger_table(), T_END)["all"]["RT900"],
            "trips": len(trips), "people": int(trips[:, 0].sum()), "stops": int(trips[:, 1].sum()),
            "full": int((trips[:, 0] >= sim.cap).sum())})
    return rows


def run():
    if FILE.exists():
        raise SystemExit(f"{FILE.name} exists already")
    with ProcessPoolExecutor(WORKERS) as pool:
        save(FILE, [r for found in pool.map(job, [(sc, rep) for sc in BUSY for rep in range(REPS)], chunksize=8)
                    for r in found])


def load_rows():
    with gzip.open(FILE, "rt", encoding="utf-8") as fh:
        return [{k: v if k == "pattern" else float(v) if k in ("load", "price", "RT900") else int(v)
                 for k, v in r.items()} for r in csv.DictReader(fh)]


def scenario_table(rows):
    """[scenario, (DCS, ours), (RT900, trips, people per trip, stops per trip, share of full trips)]"""
    total = np.zeros((len(BUSY), 2, 5))
    for r in rows:
        total[BUSY.index(tuple(r[c] for c in SCENARIO)), PRICES.index(r["price"])] += [
            r["RT900"] / REPS, r["trips"], r["people"], r["stops"], r["full"]]
    total[..., 2:] /= total[..., 1:2]
    total[..., 1] /= REPS
    return total


def report():
    values = scenario_table(load_rows())
    evening = np.array([sc[2] == "downpeak" for sc in BUSY])
    often_full = values[:, 0, 4] >= 0.5
    change = 100 * (values[:, 1] / values[:, 0] - 1)
    for title, pick in (("morning", ~evening), ("morning, half of the DCS trips are full", ~evening & often_full),
                        ("evening", evening), ("evening, half of the DCS trips are full", evening & often_full)):
        print(f"\n{title}: {pick.sum()} scenarios, ours faster in {(change[pick, 0] < 0).sum()}, "
              f"mean {change[pick, 0].mean():+.1f} %")
        for k, name in ((1, "trips"), (2, "people per trip"), (3, "stops per trip"), (4, "share of full trips")):
            dcs, ours = values[pick, :, k].mean(axis=0)
            more = (values[pick, 1, k] > values[pick, 0, k]).sum()
            print(f"   {name:20}{dcs:8.2f} -> {ours:7.2f}   more with ours in {more}"
                  + (f", mean change {change[pick, k].mean():+.1f} %, largest {change[pick, k].max():+.1f} %" if k < 4 else ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=("run", "report"))
    {"run": run, "report": report}[parser.parse_args().what]()
