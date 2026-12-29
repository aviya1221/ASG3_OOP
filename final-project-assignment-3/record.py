"""Records runs of the simulator and puts them into the page that shows both methods side by side.

The recording only writes down what the cars and the passengers do; test_record.py checks that it
changes nothing. demo.py calls this. Alone: python record.py, which writes build/demo.html.
"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import grid
import lessons
import why
from bench import ROOT, T_END, summarise
from grid import GRID, building, passengers
from ours import OurSim

TEMPLATE, PAGE = ROOT / "demo_page.html", ROOT / "build" / "demo.html"
PLACE = "/*DATA*/null"
METHODS = (0.0, why.PRICE)                       # load price of DCS and of our method
HOURS = ((16, 4, "lunch", 0.85), (10, 8, "uppeak", 1.3))      # a gain, and our largest loss
BEFORE, AFTER = 6, 68                            # seconds of the example around the call
CLOSING = 4                                      # door state of liftsim


class Recorded:
    """Writes down flights (start, from, to, end), stops (doors: open from, open, close from, closed)
    and the second at which each passenger steps in."""

    def run(self):
        self.flights, self.stops, self.stepped_in = [[] for _ in self.cars], [[] for _ in self.cars], {}
        return super().run()

    def _start_move(self, c, d, n):
        super()._start_move(c, d, n)
        self.flights[c.i].append([self.now, c.s, None, None])

    def _on_car_arrive(self, c):
        self.flights[c.i][-1][2:] = [c.target, self.now]          # the target can change on the way
        super()._on_car_arrive(c)

    def _open(self, c, sd):
        super()._open(c, sd)
        self.stops[c.i].append([self.now, c.door_t, None, None])

    def _on_transfer_end(self, c):
        super()._on_transfer_end(c)
        if c.status == CLOSING:
            self.stops[c.i][-1][2:] = [self.now, c.door_t]

    def _board(self, c, x, sd, t_start):
        before = len(c.onboard)
        result = super()._board(c, x, sd, t_start)
        for k, p in enumerate(c.onboard[before:]):
            self.stepped_in[p] = t_start + k * self.b.t_p
        return result


class RecordedSim(Recorded, OurSim):
    """Plain Python, so that no compiler is needed."""


class RecordedExample(RecordedSim):
    """Our method, but the passenger of the example gets the car that we say (as in lessons.py)."""
    car = None

    def _alloc_dcs(self, i, exclude=-1):
        if i == lessons.EXAMPLE[2] and exclude < 0:
            return self.cars[self.car], None
        return super()._alloc_dcs(i, exclude)


def typical(scenario):
    """The repetition of the check whose difference is closest to the mean of the scenario:
    (repetition, difference in %, mean difference in %, the saved RT900 of DCS and of ours)"""
    prices, rt = grid.table(grid.load_rows("check"), "RT900")
    values = rt[GRID.index(scenario)][:, [prices.index(p) for p in METHODS]]
    each = 100 * (values[:, 1] / values[:, 0] - 1)
    mean = 100 * (values[:, 1].mean() / values[:, 0].mean() - 1)
    rep = int(np.abs(each - mean).argmin())
    return rep, float(each[rep]), float(mean), values[rep].tolist()


def whole_check():
    """The result of the whole check, for the last screen."""
    prices, rt = grid.table(grid.load_rows("check"), "RT900")
    diff = grid.difference(rt)[:, prices.index(why.PRICE)]
    return {"won": int((diff < 0).sum()), "of": len(diff), "mean": round(float(diff.mean()), 1)}


def number(v):
    return None if v is None or v != v else round(float(v), 4)


def packed(sim, low, high):
    """What the page needs of one run, between two moments."""
    cars = [{"f": [[number(a), s, e, number(b)] for a, s, e, b in flights if a <= high],
             "s": [[number(v) for v in stop] for stop in stops if stop[0] <= high]}
            for flights, stops in zip(sim.flights, sim.stops)]
    people = [[p, number(sim.at[p]), sim.ao[p], sim.ad[p], sim.pcar[p], number(sim.stepped_in.get(p)),
               number(sim.alight_t[p])]
              for p in range(len(sim.ao)) if sim.at[p] <= high and not sim.alight_t[p] < low - 5]
    return {"cars": cars, "people": people, "RT900": summarise(sim.passenger_table(), T_END)["all"]["RT900"]}


def recorded(what):
    """One run: ("example", car) or (scenario, repetition, load price)"""
    if what[0] == "example":
        scenario, rep, first = lessons.EXAMPLE
        sim = RecordedExample(building(*scenario[:2]), passengers("why", *scenario, rep), T_END, load_price=why.PRICE)
        sim.car = what[1]
        sim.run()
        return packed(sim, sim.at[first] - BEFORE, sim.at[first] + AFTER)
    scenario, rep, price = what
    sim = RecordedSim(building(*scenario[:2]), passengers("check", *scenario, rep), T_END, load_price=price)
    return packed(sim.run(), 0, 3600)


def scene(scenario, runs, low, high, **more):
    b = building(*scenario[:2])
    return {"floors": b.floors, "cars": b.cars, "v": b.v, "a": b.a, "lo": low, "hi": high, "runs": runs, **more}


def make_page(path=PAGE):
    """Make the runs now, check them against the saved results and write the page."""
    chosen = {scenario: typical(scenario) for scenario in HOURS}
    jobs = [("example", lessons.CAR_B), ("example", lessons.CAR_A)]
    jobs += [(scenario, chosen[scenario][0], price) for scenario in HOURS for price in METHODS]
    with ProcessPoolExecutor(grid.WORKERS) as pool:
        runs = list(pool.map(recorded, jobs))
    scenario, rep, first = lessons.EXAMPLE
    call = float(passengers("why", *scenario, rep)["t"][first])
    order = [lessons.CAR_A, lessons.CAR_B]
    order += [c for c in range(scenario[1]) if c not in order]
    scenes = [scene(scenario, runs[:2], call - BEFORE, call + AFTER, kind="example", zero=call,
                    marked=[first, first + 1], order=order)]
    everything = whole_check()
    for k, scenario in enumerate(HOURS):
        rep, here, mean, saved = chosen[scenario]
        pair = runs[2 + 2 * k:4 + 2 * k]
        if [r["RT900"] for r in pair] != saved:
            raise SystemExit(f"The recorded runs of {scenario} are not equal to the saved results.")
        scenes.append(scene(scenario, pair, 0, 3600, kind="hour", zero=0, marked=[], order=list(range(scenario[1])),
                            rel=round(here, 1), mean=round(mean, 1), all=everything))
    html = TEMPLATE.read_text(encoding="utf-8")
    assert html.count(PLACE) == 1
    path = Path(path)
    path.parent.mkdir(exist_ok=True)
    path.write_text(html.replace(PLACE, json.dumps(scenes, separators=(",", ":"))), encoding="utf-8")
    return path


if __name__ == "__main__":
    print(make_page())
