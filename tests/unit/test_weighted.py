"""The `weighted` method (doc 07 ADR-7): score, presets, detour switch (TC-049 to TC-052)."""
import json
import random
from dataclasses import replace

import pytest

from app.elevator_sim.allocation import REGISTRY, AllocationGateway
from app.elevator_sim.config import ConfigError, ConfigLoader, WeightedConfig
from app.elevator_sim.engine import SimulationEngine
from app.elevator_sim.reorder import wrong_way
from app.elevator_sim.requests import Request, boarding_draws
from app.elevator_sim.route import PlanStop, apply_insertion, plan_insertion, wrong_way_floors
from app.elevator_sim.run import RunController
from app.elevator_sim.state import BuildingState, ElevatorState
from app.elevator_sim.weighted import PRESETS, WeightedAllocator, normalize
from tests.helpers import B2_PATH, REPO, LoadProbe, Recorder, event_rows, load, oracle, run_config, with_spec

B2 = load(B2_PATH)


def car(pos, nxt, d, load_, *stops, eid="E1"):
    return ElevatorState(eid, pos, nxt, d, load_, tuple(PlanStop(*s) for s in stops))


def random_requests(n=60, seed=3, gap_s=6.0):
    rnd, out, t = random.Random(seed), [], 0.0
    for i in range(n):
        t += rnd.expovariate(1 / gap_s)
        s, d = rnd.sample(range(10), 2)
        out.append(Request(f"R{i + 1}", round(t, 2), s, d))
    return out


def run(settings, requests, building=B2):
    alloc = REGISTRY.get("weighted", building, 75.0, settings)
    rec = Recorder()
    engine = SimulationEngine(building, run_config(method="weighted"), AllocationGateway(alloc, building),
                              boarding_draws(requests, building.seed), alloc.planner)
    engine.add_listener(rec)
    return engine.run(requests), rec


# --- score (TC-049) ---------------------------------------------------------------

def test_tc049_weights_are_normalized_to_sum_2():
    assert normalize(0.5, 0.5) == normalize(1, 1) == (1.0, 1.0)
    assert normalize(1, 0.4) == pytest.approx((2 / 1.4, 0.8 / 1.4))


def test_tc049_equal_weights_without_price_score_a_route_like_delta_w():
    bi = REGISTRY.get("best_insertion", B2, 75.0)
    w = WeightedAllocator(B2, 75.0, WeightedConfig(0.5, 0.5, False, 0.0))
    spec, c = B2.spec("E1"), car(2.0, 2, 1, 1, (6, 1, 2, 1), (8, 1, 0, 2), (3, -1, 1, 0), (0, -1, 0, 1))
    for r in (Request("R1", 7.0, 4, 9), Request("R2", 7.0, 5, 1), Request("R3", 7.0, 1, 7)):
        old = list(c.stops)
        new, *_ = apply_insertion(old, plan_insertion(old, 1, 2, r.src, r.dst), r.src, r.dst)
        score = w.route_score(spec, c.position, new, 0.0) - w.route_score(spec, c.position, old, 0.0)
        assert score == pytest.approx(bi.cost(r, c), abs=1e-9)
        assert w.best(r, c, 0.0)[1] <= score + 1e-9        # the free search never does worse


def test_tc049_unequal_weights_split_floor_wait_and_ride():
    w = WeightedAllocator(B2, 75.0, WeightedConfig(1.0, 0.4))
    spec = B2.spec("E1")
    t_on = spec.travel_time(0, 3)
    t_off = t_on + spec.door_open_s + spec.boarding_mean_s + spec.door_close_s + spec.travel_time(3, 8)
    pf, pc = normalize(1.0, 0.4)
    stops = [PlanStop(3, 1, 1, 0), PlanStop(8, 1, 0, 1)]
    assert w.route_score(spec, 0.0, stops, 0.0) == pytest.approx(pf * t_on + pc * (t_off - t_on))


def test_tc049_price_grows_with_the_people_in_the_building():
    w = WeightedAllocator(B2, 75.0, WeightedConfig(load_price=0.25))
    empty = BuildingState(0.0, (car(0.0, 0, 0, 0), car(5.0, 5, 0, 0, eid="E2")))
    busy = BuildingState(0.0, (car(0.0, 0, 1, 2, (4, 1, 3, 2), (6, 1, 0, 3)), car(5.0, 5, 0, 0, eid="E2")))
    assert w.price(empty) == 0.0
    assert w.price(busy) == pytest.approx(0.25 * 5 / 2)


# --- weights in a run (TC-050) ----------------------------------------------------

def test_tc050_half_half_and_one_one_give_identical_runs():
    reqs = random_requests()
    a, b = (run(WeightedConfig(x, x), reqs)[1].events for x in (0.5, 1.0))
    assert event_rows(a) == event_rows(b) and [e.time_s for e in a] == [e.time_s for e in b]


def test_tc050_run_file_settings_reach_the_method(tmp_path):
    data = json.loads((REPO / "config" / "run.json").read_text())
    data["simulation_config"] = str(B2_PATH)
    data["generator"]["end_s"] = 60
    data["output_dir"] = str(tmp_path)
    data["allocator"] = {"method": "weighted", "floor_weight": 1, "cabin_weight": 0.4,
                         "allow_detour": False, "load_price": 0.1}
    path = tmp_path / "w.json"
    path.write_text(json.dumps(data))
    ctl = RunController()
    result, summary, *_ = ctl.run(str(path), requests_out=str(tmp_path / "r.csv"))
    assert ctl.run_config.weighted == WeightedConfig(1, 0.4, False, 0.1)
    assert summary["allocator"] == "weighted" and not result.stopped_early
    for key, bad in (("floor_weight", 0), ("cabin_weight", 1.5), ("load_price", -1), ("allow_detour", 1)):
        wrong = {**data, "allocator": {**data["allocator"], key: bad}}
        path.write_text(json.dumps(wrong))
        with pytest.raises(ConfigError, match=key):
            ConfigLoader.load_run_config(path)
    data["esp32"] = {**data["esp32"], "enabled": True, "transport": "loopback"}
    path.write_text(json.dumps(data))
    ctl.run(str(path), requests_out=str(tmp_path / "r.csv"))      # PC copy of the firmware
    hello = json.loads(ctl.link.transport.service.received[0])
    assert hello["weighted"] == {"floor_weight": 1, "cabin_weight": 0.4, "allow_detour": False,
                                 "load_price": 0.1}


def test_defaults_are_the_balanced_preset():
    assert ConfigLoader.load_run_config("config/run.json").weighted == WeightedConfig() == PRESETS["balanced"]
    bad = replace(run_config(method="weighted"), weighted=WeightedConfig(0.0, 1.0))
    assert any("floor_weight" in p for p in bad.validate(B2, REGISTRY.names()))


# --- detour switch (TC-051) -------------------------------------------------------

@pytest.mark.parametrize("name", [n for n, s in PRESETS.items() if not s.allow_detour])
def test_tc051_no_detours_means_no_wrong_way_rider(name):
    result, _ = run(PRESETS[name], random_requests(gap_s=4.0))
    assert wrong_way(result) == 0


def test_tc051_a_detour_is_taken_only_when_allowed():
    # three waiting at 4 for the lobby, one rider from 5 going up to 9; the car is at 5
    c = car(5.0, 5, 1, 1, (9, 1, 0, 1), (4, -1, 3, 0), (0, -1, 0, 3))
    r = Request("R", 0.0, 4, 3)
    free = WeightedAllocator(B2, 75.0, WeightedConfig(1.0, 0.1, True, 0.0))
    rule = WeightedAllocator(B2, 75.0, WeightedConfig(1.0, 0.1, False, 0.0))
    routes = [apply_insertion(list(c.stops), a.best(r, c, 0.0)[0], 4, 3)[0] for a in (free, rule)]
    assert wrong_way_floors(c, routes[0]) > 0 and wrong_way_floors(c, routes[1]) == 0


def test_tc051_switching_detours_off_keeps_a_planned_detour():
    # planned with detours on: the rider to 9 first goes down to 3 (UC-07, 3a)
    c = car(5.0, 5, -1, 1, (3, -1, 1, 0), (1, -1, 0, 1), (9, 1, 0, 1))
    rule = WeightedAllocator(B2, 75.0, PRESETS["classic"])
    for src, dst in ((2, 8), (6, 2), (4, 1), (0, 9)):
        r = Request("R", 0.0, src, dst)
        ins, _, _ = rule.best(r, c, 0.0)
        new, k_on, k_off, pos = apply_insertion(list(c.stops), ins, src, dst)
        assert pos == sorted(pos)                                       # planned order kept
        assert wrong_way_floors(c, new) == wrong_way_floors(c, c.stops)  # nothing added
        ride = [q.floor for q in new[k_on:k_off + 1]]
        assert ride == sorted(ride, reverse=dst < src)                  # the new passenger rides straight


# --- whole runs (TC-052) ----------------------------------------------------------

@pytest.mark.parametrize("name", PRESETS)
def test_tc052_everyone_arrives_in_the_allocated_car(name):
    small, reqs = with_spec(B2, max_persons=2), random_requests(gap_s=3.0)
    alloc = REGISTRY.get("weighted", small, 75.0, PRESETS[name])
    engine = SimulationEngine(small, run_config(method="weighted"), AllocationGateway(alloc, small),
                              boarding_draws(reqs, small.seed), alloc.planner)
    rec, probe = Recorder(), LoadProbe(engine)
    engine.add_listener(rec)
    engine.add_listener(probe)
    result = engine.run(reqs)
    assert not result.stopped_early and all(p.arrival_s is not None for p in result.passengers)
    assert oracle(event_rows(rec.events), small) == []
    # cars run full, but nobody is sent to a full one: a position with room always exists
    assert probe.max_load == 2 and probe.violations == [] and result.retries == []


def test_tc052_the_car_drives_the_order_that_was_scored():
    alloc = WeightedAllocator(B2, 75.0)
    s = BuildingState(0.0, (car(2.0, 2, 1, 1, (6, 1, 0, 1)), car(5.0, 5, 0, 0, eid="E2")))
    r = Request("R", 0.0, 3, 8)
    c = s.car(alloc.allocate(r, s))
    assert alloc.planner(c, r, s) == alloc.best(r, c, alloc.price(s))[0]
