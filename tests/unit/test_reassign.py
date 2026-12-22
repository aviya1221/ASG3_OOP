"""Experiment reassign.py (doc 07 ADR-6): reassignment and the long-wait penalty."""
import pytest

from app.elevator_sim.allocation import REGISTRY, AllocationGateway, stop_times
from app.elevator_sim.engine import CarStop, ElevatorCar, Passenger, Phase, SimulationEngine
from app.elevator_sim.reassign import (LAMBDAS, METHODS, ReassignCar, ReassignEngine, make_engine,
                                       score_route)
from app.elevator_sim.reorder import wrong_way
from app.elevator_sim.replan import RStop, View
from app.elevator_sim.requests import Request, boarding_draws
from app.elevator_sim.route import PlanStop
from tests.helpers import B2_PATH, load, run_config
from tests.unit.test_replan import _consistent, _requests

B2 = load(B2_PATH)
SPEC = B2.elevators[0]


def pax(rid, src, dst, car="E1", call=0.0):
    return Passenger(Request(rid, call, src, dst), call, car, 1.0, 1.0)


def moving_car(target=9, seconds=2.0):
    """A car that drives from floor 0 to pick up R1 at `target`."""
    p = pax("R1", target, target - 1)
    car = ReassignCar(SPEC, 75.0)
    car.position = 0.0
    car.stops = [CarStop(target, -1, board=[p]), CarStop(target - 1, -1, alight=[p])]
    car.advance(seconds, 0.0)
    assert car.phase == Phase.MOVING
    return car, seconds


@pytest.mark.parametrize("method", METHODS[1:])
@pytest.mark.parametrize("gap", [6.0, 2.0])         # 2 s: full cars and retries
def test_every_passenger_arrives_and_the_rules_are_kept(method, gap, monkeypatch):
    reqs = _requests(gap=gap)
    engine = make_engine(B2, run_config(), reqs, B2.seed, method)
    advance = ReassignCar.advance

    def checked(self, dt, now):
        out = advance(self, dt, now)
        assert _consistent(self)
        assert len(self.passengers) <= SPEC.capacity_persons(75.0)
        return out

    monkeypatch.setattr(ReassignCar, "advance", checked)
    result = engine.run(reqs)
    assert not result.stopped_early
    served = [p for p in result.passengers if p.arrival_s is not None]
    assert len(served) == len(reqs)                 # each request chain arrives exactly once
    assert {p.request.request_id.split(".")[0] for p in served} == {r.request_id for r in reqs}
    assert all(p.request.time_s <= p.pickup_s < p.arrival_s for p in served)
    assert wrong_way(result) == 0
    assert engine._open == 0                        # nobody is left on board or in a plan
    assert not any(s.board or s.alight for c in engine.cars for s in c.stops)
    assert not any(c.passengers for c in engine.cars)
    if method == "reassign":
        assert engine.moves > 0


def test_pickup_and_dropoff_come_from_the_car_the_passenger_is_assigned_to():
    reqs = _requests(gap=2.0)
    engine = make_engine(B2, run_config(), reqs, B2.seed, "reassign")
    seen = {}

    class Listener:
        def on_event(self, e):
            if e.kind != "ASSIGN":
                seen.setdefault(e.request.request_id, []).append((e.kind, e.elevator_id, e.floor))

        def on_step(self, state):
            pass

    engine.add_listener(Listener())
    result = engine.run(reqs)
    for p in result.passengers:
        if p.arrival_s is not None:
            r = p.request
            assert seen[r.request_id] == [("PICKUP", p.elevator_id, r.src), ("DROPOFF", p.elevator_id, r.dst)]


def test_a_better_car_takes_over_and_a_braking_car_keeps_its_passenger():
    bi = REGISTRY.get("best_insertion", B2, 75.0)
    for braking in (False, True):
        engine = ReassignEngine(B2, run_config(), AllocationGateway(bi, B2), {"R1": (0.0, 0.0)})
        far, near = engine.cars[:2]
        near.position = 9.0
        p = pax("R1", 9, 8, far.spec.id)
        far.position = 0.0
        far.stops = [CarStop(9, -1, board=[p]), CarStop(8, -1, alight=[p])]
        t = 0.0
        far.advance(0.1, t)
        t += 0.1
        while braking and not far.committed():
            far.advance(0.1, t)
            t += 0.1
        engine._memo = {}
        moved = engine._improve(t)
        assert moved is not braking
        assert p.elevator_id == (far if braking else near).spec.id
        assert bool(near.stops) is not braking


def test_emptied_moving_car_stops_at_the_next_floor_with_closed_doors():
    car, t = moving_car()
    nxt = car.next_floor()
    assert nxt < 9
    car.set_stops([], t)
    for _ in range(100):
        events, refused = car.advance(0.1, t)
        t += 0.1
        assert not events and not refused
    assert (car.phase, car.position, car.speed, car.stops_made) == (Phase.IDLE, nxt, 0.0, 0)


def test_turning_car_serves_a_stop_behind_it():
    car, t = moving_car()
    p = pax("R2", 0, 3)
    car.set_stops([CarStop(0, 1, board=[p]), CarStop(3, 1, alight=[p])], t)
    assert car.turning
    for _ in range(1000):
        car.advance(0.1, t)
        t += 0.1
    assert p.arrival_s is not None and car.position == 3.0


def test_turning_car_drives_on_for_a_new_stop_ahead():
    car, t = moving_car()
    car.set_stops([], t)
    p = pax("R2", 8, 9)
    car.stops = [CarStop(8, 1, board=[p]), CarStop(9, 1, alight=[p])]
    car.advance(0.1, t)
    assert not car.turning and car.leg.target == 8


def test_score_is_the_doc05_estimate_plus_the_squared_floor_waits():
    route = [RStop(4, 1, (0,), ()), RStop(6, 1, (1,), ()), RStop(9, 1, (), (0, 1))]
    view = View(2.0, 2, 1, 0, True, False, {1: 0, -1: 0}, route, {0: 4, 1: 6}, {0: 9, 1: 9}, {0: 10.0, 1: 30.0})
    times = stop_times(SPEC, 2.0, [PlanStop(q.floor, q.dir, len(q.on), len(q.off)) for q in route], 40.0)
    base = 2 * times[2]
    late = (times[0] - 10.0) ** 2 + (times[1] - 30.0) ** 2
    assert score_route(SPEC, view, route, 40.0, 0.0) == pytest.approx(base)
    assert score_route(SPEC, view, route, 40.0, 0.02) == pytest.approx(base + 0.02 * late)


def test_default_engine_and_registry_are_unchanged():
    reqs = _requests(30)
    bi = REGISTRY.get("best_insertion", B2, 75.0)
    gateway = AllocationGateway(bi, B2)
    plain = SimulationEngine(B2, run_config(), gateway, boarding_draws(reqs, B2.seed))
    off = ReassignEngine(B2, run_config(), gateway, boarding_draws(reqs, B2.seed), reassign=False)
    assert all(type(c) is ElevatorCar for c in plain.cars)
    a, b = plain.run(reqs), off.run(reqs)
    assert [(p.pickup_s, p.arrival_s) for p in a.passengers] == [(p.pickup_s, p.arrival_s) for p in b.passengers]
    assert not {"reassign", "replan_penalty"} & set(REGISTRY.names())
    assert len(LAMBDAS) >= 2
