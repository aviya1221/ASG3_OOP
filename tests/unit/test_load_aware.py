"""Experiment load_aware.py (doc 07 ADR-6): a price for the car's remaining route time."""
import pytest

from app.elevator_sim.allocation import REGISTRY
from app.elevator_sim.engine import ElevatorCar
from app.elevator_sim.load_aware import LoadAwareAllocator, make_engine, methods_for, open_ranges, route_end
from app.elevator_sim.reassign import ReassignCar, score_route
from app.elevator_sim.reorder import wrong_way
from app.elevator_sim.replan import RStop, View
from app.elevator_sim.requests import Request
from app.elevator_sim.route import PlanStop
from app.elevator_sim.state import ElevatorState
from tests.helpers import B2_PATH, load, run_config
from tests.unit.test_replan import _consistent, _requests

B2 = load(B2_PATH)
SPEC = B2.elevators[0]


@pytest.mark.parametrize("method", methods_for([1.0])[1:])
@pytest.mark.parametrize("gap", [6.0, 2.0])         # 2 s: full cars and retries
def test_allocations_are_final_and_the_rules_are_kept(method, gap, monkeypatch):
    reqs = _requests(gap=gap)
    engine = make_engine(B2, run_config(), reqs, B2.seed, method)
    seen = {}

    class Listener:
        def on_event(self, e):
            seen.setdefault(e.request.request_id, []).append((e.kind, e.elevator_id))

        def on_step(self, state):
            pass

    for cls in (ElevatorCar, ReassignCar):
        def checked(self, dt, now, advance=cls.advance):
            out = advance(self, dt, now)
            assert _consistent(self)
            assert len(self.passengers) <= SPEC.capacity_persons(75.0)
            return out
        monkeypatch.setattr(cls, "advance", checked)
    engine.add_listener(Listener())
    result = engine.run(reqs)
    assert not result.stopped_early
    served = [p for p in result.passengers if p.arrival_s is not None]
    assert len(served) == len(reqs)
    assert {p.request.request_id.split(".")[0] for p in served} == {r.request_id for r in reqs}
    assert wrong_way(result) == 0
    assert getattr(engine, "moves", 0) == 0
    for p in served:                                # the first car shown is the car that serves
        assert seen[p.request.request_id] == [(k, p.elevator_id) for k in ("ASSIGN", "PICKUP", "DROPOFF")]


def test_route_end_includes_the_last_stop():
    stops = [PlanStop(4, 1, 1, 0), PlanStop(9, 1, 0, 1)]
    doors = SPEC.door_open_s + SPEC.boarding_mean_s + SPEC.door_close_s
    want = 10.0 + SPEC.travel_time(0, 4) + doors + SPEC.travel_time(4, 9) + doors
    assert route_end(SPEC, 0.0, stops, 10.0) == pytest.approx(want)
    assert route_end(SPEC, 0.0, [], 10.0) == 10.0
    route = [RStop(4, 1, (0,), ()), RStop(9, 1, (), (0,))]
    view = View(0.0, 0, 1, 0, True, False, {1: 0, -1: 0}, route, {0: 4}, {0: 9}, {0: 10.0})
    assert (score_route(SPEC, view, route, 10.0, 0.0, 2.0) - score_route(SPEC, view, route, 10.0, 0.0)
            == pytest.approx(2.0 * want))


def test_cost_is_delta_w_plus_mu_times_the_added_route_time():
    r = Request("R1", 5.0, 2, 8)
    car = ElevatorState(elevator_id=SPEC.id, position=0.0, direction=1, next_floor=0, load=0,
                        stops=(PlanStop(3, 1, 1, 0), PlanStop(6, 1, 0, 1)))
    costs = [LoadAwareAllocator(B2, 75.0, mu).evaluate(r, car)[0] for mu in (0.0, 1.0, 3.0)]
    base = REGISTRY.get("best_insertion", B2, 75.0).evaluate(r, car)[0]
    new = [PlanStop(2, 1, 1, 0), PlanStop(3, 1, 1, 0), PlanStop(6, 1, 0, 1), PlanStop(8, 1, 0, 1)]
    added = route_end(SPEC, 0.0, new, 5.0) - route_end(SPEC, 0.0, list(car.stops), 5.0)
    assert added > 0
    assert costs == pytest.approx([base, base + added, base + 3 * added])


def test_mu_zero_is_best_insertion():
    reqs = _requests(30)
    a, b = (make_engine(B2, run_config(), reqs, B2.seed, m).run(reqs) for m in ("best_insertion", "load_m0"))
    assert [(p.elevator_id, p.pickup_s, p.arrival_s) for p in a.passengers] \
        == [(p.elevator_id, p.pickup_s, p.arrival_s) for p in b.passengers]


def test_open_ranges_changes_only_the_served_floors():
    b = open_ranges(B2)
    assert all(e.served_floors == set(B2.floors) for e in b.elevators)
    assert [e.id for e in b.elevators] == [e.id for e in B2.elevators] and b.floors == B2.floors


def test_experiment_is_not_in_the_registry():
    assert REGISTRY.names() == ["nearest_car", "eta", "best_insertion", "weighted"]
