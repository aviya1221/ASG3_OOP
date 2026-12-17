"""ConfigLoader, Building, ElevatorSpec, RunConfig (TC-001, TC-003, TC-004, TC-021)."""
import copy
import json
import math

import pytest

from app.elevator_sim.allocation import REGISTRY
from app.elevator_sim.config import ConfigError, ConfigLoader, floors_of
from tests.helpers import B1_PATH, B2_PATH, load, run_config


def test_tc001_building_loaded_from_valid_json():
    data = json.loads(B2_PATH.read_text())
    b = load(B2_PATH)
    assert (b.min_floor, b.max_floor, b.lobby, b.seed) == (0, 9, 0, data["seed"])
    assert [e.id for e in b.elevators] == ["E1", "E2"]
    for spec, raw in zip(b.elevators, data["building"]["elevators"]):
        assert spec.max_speed == raw["max_speed_floors_per_s"]
        assert spec.acceleration == raw["acceleration_floors_per_s2"]
        assert (spec.door_open_s, spec.door_close_s) == (raw["door_open_s"], raw["door_close_s"])
        assert (spec.max_persons, spec.max_weight_kg) == (raw["max_persons"], raw["max_weight_kg"])
        assert spec.initial_floor == raw["initial_floor"]
        assert spec.boarding_mean_s == raw["boarding_time_s"]["mean"]
    assert b.has_floor(9) and not b.has_floor(10) and not b.has_floor(-1)
    assert b.spec("E2").initial_floor == 5
    with pytest.raises(KeyError):
        b.spec("E9")


def test_floors_of_range_and_list():
    assert floors_of({"min": 2, "max": 4}) == [2, 3, 4]
    assert floors_of([5, 1, 3]) == [1, 3, 5]


def _write_invalid(tmp_path, mutate, name):
    data = json.loads(B2_PATH.read_text())
    mutate(data)
    p = tmp_path / f"{name}.json"
    p.write_text(json.dumps(data))
    return p


@pytest.mark.parametrize("name, mutate, where", [
    ("missing_speed", lambda d: d["building"]["elevators"][0].pop("max_speed_floors_per_s"),
     "elevators/0"),
    ("persons_text", lambda d: d["building"]["elevators"][0].__setitem__("max_persons", "eight"),
     "elevators/0/max_persons"),
    ("unknown_field", lambda d: d["building"].__setitem__("colour", "red"), "building"),
    ("init_unserved", lambda d: d["building"]["elevators"][1].__setitem__(
        "floors", {"min": 0, "max": 3}), "elevators/1/initial_floor"),
    ("duplicate_id", lambda d: d["building"]["elevators"][1].__setitem__("id", "E1"),
     "elevators/1/id"),
])
def test_tc003_invalid_json_rejected_with_field(tmp_path, name, mutate, where):
    path = _write_invalid(tmp_path, mutate, name)
    with pytest.raises(ConfigError) as exc:
        ConfigLoader.load_building(path)
    assert where in str(exc.value)


def test_tc003_negative_floor_count_rejected(tmp_path):
    path = _write_invalid(tmp_path, lambda d: d["building"].__setitem__(
        "floors", {"min": 9, "max": 0}), "negative")
    with pytest.raises((ConfigError, IndexError, ValueError)):
        ConfigLoader.load_building(path)


def test_tc004_run_file_loaded_and_unknown_method_named(tmp_path):
    rc = ConfigLoader.load_run_config("config/run.json")
    assert rc.method == "best_insertion" and rc.mode == "pc" and rc.generator.profile == "mixed"
    b = load(B2_PATH)
    assert rc.validate(b, REGISTRY.names()) == []
    bad = run_config(method="round_robin")
    problems = bad.validate(b, REGISTRY.names())
    assert len(problems) == 1 and "method" in problems[0]
    zero_dt = run_config(dt_s=0.0)
    assert any("time_step_s" in p for p in zero_dt.validate(b, REGISTRY.names()))


def test_run_file_needs_exactly_one_request_source(tmp_path):
    data = json.loads(open("config/run.json").read())
    data["requests_file"] = "data/requests/run.csv"
    p = tmp_path / "both.json"
    p.write_text(json.dumps(data))
    with pytest.raises(ConfigError, match="generator|exactly one"):
        ConfigLoader.load_run_config(p)
    data2 = copy.deepcopy(json.loads(open("config/run.json").read()))
    data2["generator"]["end_s"] = 0
    p2 = tmp_path / "window.json"
    p2.write_text(json.dumps(data2))
    with pytest.raises(ConfigError, match="end_s"):
        ConfigLoader.load_run_config(p2)


def test_tc021_travel_time_trapezoid_and_triangle():
    spec = load(B1_PATH).elevators[0]       # 2 floors/s, 1 floor/s^2
    assert spec.travel_time(0, 9) == pytest.approx(6.5)
    assert spec.travel_time(0, 2) == pytest.approx(2 * math.sqrt(2))
    assert spec.travel_time(4, 4) == 0.0
    assert spec.travel_time(9, 0) == spec.travel_time(0, 9)


def test_capacity_and_boarding_time():
    spec = load(B1_PATH).elevators[0]
    assert spec.capacity_persons(75) == min(8, 630 // 75)
    assert spec.boarding_time(0.0) == 1.0
    assert spec.boarding_time(-10.0) == 1.0                 # std 0 in B1
    from dataclasses import replace
    assert replace(spec, boarding_std_s=0.5).boarding_time(-10.0) == spec.boarding_min_s
    assert spec.serves(0) and not spec.serves(10)
