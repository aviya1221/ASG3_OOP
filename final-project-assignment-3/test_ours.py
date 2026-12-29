"""Checks that our rule was put into the benchmark correctly. Uses separate passenger
streams (key 9999), never the official ones."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from bench import BUILDINGS, Sim
from liftsim import PATTERNS, flight_time_table, generate_arrivals, handling_capacity
from ours import OurSim

T_END = 2400.0
CASES = [(b, p, x) for b in range(3) for p in ("uppeak", "lunch", "downpeak") for x in (0.5, 1.3)]


def passengers(b, pattern, load):
    building = BUILDINGS[b]
    rate = load * handling_capacity(building)["HC5"] / 300.0
    key = (9999, b, list(PATTERNS).index(pattern), int(load * 100))
    return generate_arrivals(building.floors, PATTERNS[pattern], rate, T_END, key)


def one_passenger(src, dst):
    return {"t": np.array([10.0]), "o": np.array([src]), "d": np.array([dst]), "u": np.array([0.5])}


@pytest.mark.parametrize("b,pattern,load", CASES)
def test_price_zero_is_exactly_dcs(b, pattern, load):
    a = passengers(b, pattern, load)
    dcs = Sim(BUILDINGS[b], "DCS", a, T_END).run().passenger_table()
    ours = OurSim(BUILDINGS[b], a, T_END, load_price=0.0).run().passenger_table()
    for column in ("board", "alight", "car"):
        np.testing.assert_array_equal(dcs[column], ours[column])


def assert_everyone_leaves_at_the_target(s):
    """`s` is a finished run made with debug=True."""
    opened = {}
    for t, car, floor, what in s.pos_log:
        if what == "open":
            opened.setdefault(car, []).append((t, floor))
    left = 0
    for p, t in enumerate(s.alight_t):
        if not math.isnan(t):
            left += 1
            assert s.board_t[p] >= s.atl[p] and t > s.board_t[p]
            stop = [floor for when, floor in opened[s.pcar[p]] if when < t][-1]
            assert stop == s.ad[p]                                       # leaves at the target
    assert left > 0


class Recorder(OurSim):
    """Remembers every allocation and whether the previous car was full at that moment."""

    def run(self):
        self.given, self.bad_moves, self.moves = {}, 0, 0
        return super().run()

    def _give_pickup(self, i, c):
        if i in self.given:
            before = self.cars[self.given[i]]
            self.moves += 1
            self.bad_moves += not (before.load >= self.cap and before.floor == self.ao[i])
        self.given[i] = c.i
        super()._give_pickup(i, c)


@pytest.mark.parametrize("b,pattern,load", CASES)
def test_rules_hold_with_the_price(b, pattern, load):
    a = passengers(b, pattern, load)
    s = Recorder(BUILDINGS[b], a, T_END, load_price=0.25, debug=True).run()
    assert max(entry[5] for entry in s.blog) <= s.cap                    # never over capacity
    assert s.bad_moves == 0                                              # final unless the car was full
    assert_everyone_leaves_at_the_target(s)


def test_passengers_are_moved_only_in_overload():
    """The check above is not empty: at 1.3 some cars are full and passengers are moved."""
    s = Recorder(BUILDINGS[0], passengers(0, "uppeak", 1.3), T_END).run()
    assert s.moves > 0


def test_the_price_changes_decisions():
    a = passengers(1, "lunch", 1.3)
    dcs = Sim(BUILDINGS[1], "DCS", a, T_END).run().passenger_table()
    ours = OurSim(BUILDINGS[1], a, T_END, load_price=0.25).run().passenger_table()
    assert (dcs["car"] != ours["car"]).any()


def test_route_end_by_hand():
    """Idle car at the lobby, one passenger 0 -> 5: open, board, close, fly, open, leave, close."""
    b = BUILDINGS[0]
    s = OurSim(b, one_passenger(0, 5), T_END)
    s.now = 10.0
    new, _, _ = s._plan(s.cars[0], (0, UP := 1, 1, {5: 1}, 1))
    people = {("x", 0, UP): 1, ("xd", 5): 1}
    stop = b.t_open + b.t_p + b.t_close
    assert s._route_end(new, people) == pytest.approx(10.0 + stop + flight_time_table(b)[0][5] + stop)
    assert s._route_end({}, {}) == 10.0


@pytest.mark.parametrize("load_price", [0.1, 0.25, 1.0])
def test_same_price_as_our_project(load_price):
    """mu equals WeightedAllocator.price of the project for the same people in the building.
    Skipped when the code of the earlier project is not in the folder above this one."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    pytest.importorskip("app.elevator_sim", reason="needs the code of github.com/aviya1221/ASG3_OOP")
    from app.elevator_sim.config import WeightedConfig
    from app.elevator_sim.route import PlanStop
    from app.elevator_sim.state import BuildingState, ElevatorState
    from app.elevator_sim.weighted import WeightedAllocator

    s = OurSim(BUILDINGS[0], passengers(0, "lunch", 1.0), 900.0, load_price=load_price).run()
    cars = tuple(ElevatorState(f"E{c.i}", c.floor, c.floor, 0, c.load,
                               tuple(PlanStop(f, d, len(w), 0) for (f, d), w in c.pick.items()))
                 for c in s.cars)
    project = WeightedAllocator(None, 75, WeightedConfig(load_price=load_price))
    assert s._mu() > 0
    assert s._mu() == pytest.approx(project.price(BuildingState(900.0, cars)))
