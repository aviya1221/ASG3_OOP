"""Checks of the design, the statistics and the guards of grid.py. No result is computed here."""
import numpy as np
import pytest

import grid
from bench import BUILDINGS
from fast import LIBRARY, FastSim
from grid import GRID, PRICES, building, check_prices, choose, difference, job, passengers, problems, resampled, verdict

needs_core = pytest.mark.skipif(not LIBRARY.exists(), reason="build core.dll first (see fast.py)")


def rows(reps=1, prices=(0.0, 0.1)):
    return [dict(zip(grid.SCENARIO, sc)) | {"price": p, "rep": rep, "n": 100 + rep, "RT900": 50.0}
            for sc in GRID for rep in range(reps) for p in prices]


def test_the_design_is_the_one_in_the_protocol():
    assert len(GRID) == len(set(GRID)) == 360
    assert len(GRID) * grid.REPS * len(PRICES) == 57_600
    assert len(GRID) * grid.REPS * len(check_prices(0.1)) == 21_600


def test_the_three_buildings_of_the_paper_are_included_unchanged():
    for paper in BUILDINGS:
        ours = building(paper.floors, paper.cars)
        assert {**vars(ours), "name": ""} == {**vars(paper), "name": ""}


def test_every_stage_and_scenario_has_its_own_passengers():
    first = {passengers(stage, *sc, rep)["t"][0] for stage in grid.SEED_KEY
             for sc in GRID[::7] for rep in (0, 19)}
    assert len(first) == len(grid.SEED_KEY) * len(GRID[::7]) * 2
    assert 2027 not in grid.SEED_KEY.values() and 9999 not in grid.SEED_KEY.values()


@needs_core
def test_counting_changes_nothing():
    scenario = (16, 4, "uppeak", 1.0)
    row = job(("verify", scenario, 0, (0.1,)))[0]
    plain = FastSim(building(16, 4), passengers("verify", *scenario, 0), grid.T_END, load_price=0.1).run()
    assert row["RT900"] == grid.summarise(plain.passenger_table(), grid.T_END)["all"]["RT900"]
    assert row["choices"] == plain.n_alloc
    assert 1 <= row["trip_floors"] / row["trips"] <= row["trip_people"] / row["trips"] <= 13
    assert row["openings"] > row["trips"] > 0


def test_difference_is_the_ratio_of_the_means():
    values = np.array([[[100.0, 80.0], [300.0, 280.0]]])        # means 200 and 180
    assert difference(values) == pytest.approx(np.array([[0.0, -10.0]]))


def test_all_prices_use_the_same_repetitions(monkeypatch):
    monkeypatch.setattr(grid, "RESAMPLES", 200)
    dcs = np.random.default_rng(0).uniform(50, 500, (3, 20))
    values = np.stack([dcs, 0.9 * dcs, 1.2 * dcs], axis=-1)
    assert resampled(values) == pytest.approx(np.broadcast_to([0, -10, 20], (200, 3, 3)))


def test_the_lowest_mean_is_chosen_and_never_dcs():
    prices = (0.0, 0.1, 0.25)
    assert choose(prices, np.array([[0, -1, -5], [0, -2, 3]])) == 0.1
    assert choose(prices, np.array([[0, 4, 2]])) == 0.25        # also when DCS is better


def test_prices_of_the_check():
    assert check_prices(0.05) == (0.0, 0.05, 0.25)
    assert check_prices(0.5) == (0.0, 0.25, 0.5)
    assert check_prices(0.25) == (0.0, 0.1, 0.25)


@pytest.mark.parametrize("low, high, expected", [
    (-7, -3, "our method won"), (3, 7, "DCS won"), (-1, 1, "no decision"), (-1, 0, "no decision")])
def test_verdict(low, high, expected):
    assert verdict(low, high) == expected


def test_table_puts_every_value_in_its_place():
    data = rows(reps=2)
    for i, r in enumerate(data):
        r["RT900"] = float(i)
    prices, values = grid.table(data[::-1], "RT900")
    assert prices == [0.0, 0.1]
    assert values.ravel().tolist() == list(range(len(data)))


def test_problems_are_found():
    prices = (0.0, 0.1)
    assert problems(rows(), prices, 1) == []
    assert problems(rows()[1:], prices, 1) == ["missing or unknown runs"]
    assert problems(rows() + rows()[:1], prices, 1) == ["repeated runs"]
    broken = rows()
    broken[0]["RT900"] = float("nan")
    assert problems(broken, prices, 1) == ["missing values"]
    broken = rows()
    broken[0]["n"] = 1
    assert problems(broken, prices, 1) == ["the prices did not get the same passengers"]


@pytest.mark.parametrize("stage", ("search", "check"))
def test_a_stage_is_not_repeated(stage, tmp_path, monkeypatch):
    monkeypatch.setattr(grid, "results_file", lambda s: tmp_path / s)
    (tmp_path / stage).write_text("done")
    with pytest.raises(SystemExit):
        grid.run(stage)


def test_results_survive_the_file(tmp_path, monkeypatch):
    monkeypatch.setattr(grid, "results_file", lambda s: tmp_path / s)
    data = [r | {"R600": 1 / 3, "trips": 7} for r in rows()]
    grid.save(tmp_path / "search", data)
    assert grid.load_rows("search") == data


@pytest.mark.skipif(not grid.results_file("search").exists(), reason="needs the results of the search")
def test_the_patterns_describe_the_search():
    """They were written from it, so they must all hold there."""
    found = list(grid.patterns(grid.load_rows("search")))
    assert len(found) == 10 and all(holds for _, _, holds in found)
