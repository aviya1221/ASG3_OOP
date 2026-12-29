"""Tests of lessons.py: python -m pytest test_lessons.py"""
import numpy as np
import pytest

import grid
import lessons
import why
from bench import T_END
from fast import FastSim
from grid import GRID, building, passengers


@pytest.fixture(scope="module")
def chosen():
    return lessons.example()


def test_example_is_the_situation_that_the_notes_describe(chosen):
    scenario, passenger = lessons.EXAMPLE
    stream = passengers("why", *scenario, 0)
    sim = FastSim(building(*scenario[:2]), stream, T_END, load_price=why.PRICE)
    assert (sim.ao[passenger], sim.ad[passenger]) == (0, 3)
    mu, cars = chosen
    assert mu == pytest.approx(0.35)                             # 7 people, 3 cars, load price 0.15
    assert min(cars, key=lambda c: c["DCS"])["car"] == 1
    assert min(cars, key=lambda c: c["ours"])["car"] == 2


def test_example_adds_up(chosen):
    mu, cars = chosen
    for c in cars:
        assert c["DCS"] == pytest.approx(c["own"] + c["others"])
        assert c["ours"] == pytest.approx(c["DCS"] + mu * c["longer"])
        assert c["longer"] == pytest.approx(c["end_after"] - c["end_before"])
        assert c["stops"] == sorted(c["stops"], key=lambda s: s[1])
    joins, new_trip = cars[2], cars[1]
    assert [f for f, _ in new_trip["stops"]] == [9, 0, 3]
    assert [f for f, _ in joins["stops"]] == [0, 0, 3, 4, 5]
    assert round(joins["others"], 1) == 19.0 and new_trip["others"] == 0      # two people, 9.5 s each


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
