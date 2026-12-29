"""Tests of lessons.py: python -m pytest test_lessons.py"""
import numpy as np
import pytest

import grid
import lessons
import why
from bench import T_END
from fast import LIBRARY, FastSim
from grid import GRID, building, passengers

needs_library = pytest.mark.skipif(not LIBRARY.exists(), reason="build core.dll first (see fast.py)")


@pytest.fixture(scope="module")
def chosen():
    return lessons.example()


def test_example_is_the_situation_that_the_notes_describe(chosen):
    mu, cars = chosen
    assert mu == pytest.approx(0.15)                             # 3 people, 3 cars, load price 0.15
    assert min(cars, key=lambda c: c["DCS"])["car"] == lessons.CAR_B
    assert min(cars, key=lambda c: c["ours"])["car"] == lessons.CAR_A
    a, b = cars[lessons.CAR_A], cars[lessons.CAR_B]
    assert [f for f, _ in a["stops"]] == [4, 4, 0]               # it stops on floor 4 anyway
    assert [f for f, _ in b["stops"]] == [4, 0] and b["end_before"] == 0          # it has nothing to do
    assert a["others"] == b["others"] == 0


def test_example_adds_up(chosen):
    mu, cars = chosen
    for c in cars:
        assert c["DCS"] == pytest.approx(c["own"] + c["others"])
        assert c["ours"] == pytest.approx(c["DCS"] + mu * c["longer"])
        assert c["longer"] == pytest.approx(c["end_after"] - c["end_before"])


@needs_library
def test_story_is_complete():
    """Nobody's time changes before the choice; the run with car A is the run of our method; and the
    two runs become the same again long before the end."""
    scenario, rep, first = lessons.EXAMPLE
    people = lessons.story()
    assert [p["passenger"] for p in people[:2]] == [first, first + 1] and len(people) == 8
    assert (people[0]["from"], people[0]["to"]) == (4, 0) and people[1]["from"] == 0
    assert people[-1]["call"] < 200
    sim = FastSim(building(*scenario[:2]), passengers("why", *scenario, rep), T_END, load_price=why.PRICE).run()
    for p in people:
        assert sim.alight_t[p["passenger"]] - sim.at[p["passenger"]] == pytest.approx(p["total_A"])
    slower = [p["passenger"] for p in people if p["total_A"] > p["total_B"]]
    assert slower == [first]                                     # only the first passenger pays


@needs_library
def test_course_of_events_is_the_one_in_the_notes():
    dcs, ours = ([(round(t), c, what) for t, c, what in lessons.events(sim)] for sim in lessons.both_runs())
    assert (4, "B", "leaves floor 0, 0 inside") in dcs                 # empty, just before passenger 2 comes
    assert {(15, "A", "opens on floor 4, 1 inside"), (15, "B", "opens on floor 4, 0 inside")} <= set(dcs)
    assert (21, "A", "leaves floor 4, 0 inside") in dcs                # both were there, and car A goes on empty
    assert (8, "B", "opens on floor 0, 0 inside") in ours              # it is still there for passenger 2
    assert [t for t, c, what in ours if c == "A" and what.startswith("opens on floor 4")] == [15, 22]


def test_queue_file_holds_the_same_runs_as_the_explanation():
    rows, runs = lessons.load_rows("queue"), why.load_rows("rules")
    assert len(rows) == 3 * why.REPS * 13
    expected = {(r["rule"], r["rep"]): r["RT900"] for r in runs
                if tuple(r[k] for k in grid.SCENARIO) == lessons.QUEUE and r["rule"] in why.RULES}
    assert {(r["rule"], r["rep"]): r["RT900"] for r in rows} == pytest.approx(expected)


def test_queue_starts_empty_and_the_limit_holds():
    rows = lessons.load_rows("queue")
    assert all(r["waiting"] == 0 for r in rows if r["second"] == 0)
    places = building(*lessons.QUEUE[:2]).cap
    assert max(r["mu"] for r in rows if r["rule"] == "limited") <= why.PRICE * places / 2 + 1e-9
    assert all(r["mu"] == 0 for r in rows if r["rule"] == "DCS")


def test_trip_kinds_cover_every_different_choice():
    rows = lessons.load_rows("trips")
    assert [tuple(r[k] for k in grid.SCENARIO) for r in rows] == lessons.TRIP_GRID
    for r in rows:
        for method in ("DCS", "ours"):
            assert sum(r[f"{k}_{method}"] for k in lessons.KINDS) == r["differ"] <= r["lobby"]


def test_kind_of_trip():
    sim = lessons.TripSim(building(10, 3), passengers("why", 10, 3, "uppeak", 1.0, 0), T_END, load_price=0.15)
    car, person = sim.cars[0], next(i for i, f in enumerate(sim.ao) if f == 0)
    floor = sim.ad[person]
    assert sim._kind(car, floor) == 0
    car.pick[0, 1] = [person]
    assert sim._kind(car, floor) == 1
    assert sim._kind(car, floor % 10 + 1) == 2


def test_knowledge_chooses_the_right_price_for_each_group():
    """Price 1 is 10 % faster in the morning and 10 % slower otherwise; price 2 the other way round."""
    morning = np.array([sc[2] == "uppeak" for sc in GRID])
    mean = np.stack([np.full(len(GRID), 100.0), np.where(morning, 90, 110), np.where(morning, 110, 90)], axis=1)
    found = lessons.knowledge(np.repeat(mean[:, None], 4, axis=1), draws=2)
    assert found["the traffic"] == pytest.approx([-10, -10, 360])
    assert found["everything"] == pytest.approx([-10, -10, 360])
    assert found["nothing (one price for all)"][0] > -5


def test_by_state_covers_the_morning():
    lines = list(lessons.by_state())
    assert sum(line[2] for line in lines) == 120
    prices, rt = grid.table(grid.load_rows("check"), "RT900")
    lost = grid.difference(rt)[[sc[2] == "uppeak" for sc in GRID], prices.index(why.PRICE)] > 0
    assert sum(line[3] for line in lines) == lost.sum()


def test_dcs_in_the_rush_changes_only_the_overloaded_morning():
    prices, rt = grid.table(grid.load_rows("check"), "RT900")
    ours = grid.difference(rt)[:, prices.index(why.PRICE)]
    rush = np.array([sc[2] == "uppeak" and sc[3] > 1 for sc in GRID])
    mean, faster, slower, worst = lessons.dcs_in_the_rush()
    assert rush.sum() == 40
    assert mean == pytest.approx(ours[~rush].sum() / len(GRID))
    assert faster + slower + 40 == len(GRID)
    assert worst == pytest.approx(ours[~rush].max())
