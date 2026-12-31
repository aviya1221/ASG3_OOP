"""Checks of evening.py. No result is computed here."""
import pytest

import evening
from evening import BUSY, PRICES, REPS, TripsSim
from fast import LIBRARY
from grid import building, passengers
from bench import T_END

needs_core = pytest.mark.skipif(not LIBRARY.exists(), reason="build core.dll first (see fast.py)")


@needs_core
def test_watching_the_trips_changes_nothing_and_the_trips_are_possible():
    from grid import CountedSim
    for pattern in ("uppeak", "downpeak"):
        stream = passengers("why", 10, 3, pattern, 1.3, 0)
        plain, watched = (cls(building(10, 3), stream, T_END, load_price=0.15).run() for cls in (CountedSim, TripsSim))
        assert (plain.passenger_table()["alight"] == watched.passenger_table()["alight"]).sum() > 100
        trips = watched.up if pattern == "uppeak" else watched.down
        assert trips and all(1 <= people <= watched.cap and 1 <= stops <= 10 for people, stops in trips)
        if pattern == "uppeak":
            assert len(trips) == plain.count["trips"] and sum(t[0] for t in trips) == plain.count["trip_people"]


def test_the_saved_file_has_every_run():
    rows = evening.load_rows()
    assert len(BUSY) == 80
    assert len({(r["floors"], r["cars"], r["pattern"], r["load"], r["rep"], r["price"]) for r in rows}) == \
        len(rows) == len(BUSY) * REPS * len(PRICES)


def test_our_method_wins_every_busy_evening_and_hardly_adds_stops():
    values = evening.scenario_table(evening.load_rows())
    late = [sc[2] == "downpeak" for sc in BUSY]
    assert (values[late, 1, 0] < values[late, 0, 0]).all()
    stops = values[:, 1, 3] / values[:, 0, 3] - 1
    assert abs(stops[late].mean()) < 0.01 < 0.05 < stops[[not x for x in late]].mean()
