"""Allocation methods behind one interface (EDD-Allocator, doc 07).

The three methods of this file use the same route model (route.py) and differ only
in the score; the lowest score wins, ties (within EPS) go to the car listed first
(ADR-5). A method keeps nothing between calls and uses no randomness (REQ-23).
"""
from __future__ import annotations

from .config import Building, ElevatorId, ElevatorSpec
from .requests import Request
from .route import PlanStop, apply_insertion, plan_insertion
from .state import BuildingState, ElevatorState

COST_EPS = 1e-6   # seconds (ADR-5)


class AllocationError(RuntimeError):
    pass


class LinkError(AllocationError):
    """The ESP32 link failed (retries used up, link lost): the run stops (REQ-65)."""


class Allocator:
    """Interface: allocate(request, state) -> ElevatorId."""

    NAME = ""

    def name(self) -> str:
        return self.NAME

    def allocate(self, request: Request, state: BuildingState) -> ElevatorId:
        raise NotImplementedError


def stop_times(spec: ElevatorSpec, position: float, stops: list[PlanStop], t: float) -> list[float]:
    """Estimated arrival time at every stop (doc 07, "Estimated stop times")."""
    times, prev, dwell, clock = [], position, 0.0, t
    for q in stops:
        clock += dwell + spec.travel_time(prev, q.floor)
        times.append(clock)
        dwell = spec.door_open_s + spec.boarding_mean_s * (q.on + q.off) + spec.door_close_s
        prev = q.floor
    return times


def route_end(spec, position: float, stops, t: float) -> float:
    """Time the doors close after the last stop of the route (t if it is empty)."""
    if not stops:
        return t
    q = stops[-1]
    return (stop_times(spec, position, stops, t)[-1]
            + spec.door_open_s + spec.boarding_mean_s * (q.on + q.off) + spec.door_close_s)


class RouteAllocator(Allocator):
    """Shared decision loop of doc 07's pseudocode; subclasses give `score`."""

    def __init__(self, building: Building, passenger_weight_kg: float):
        self.building = building
        self.weight = passenger_weight_kg

    def score(self, request: Request, car: ElevatorState, spec: ElevatorSpec,
              old: list[PlanStop], new: list[PlanStop], k_on: int, k_off: int,
              pos_in_new: list[int]) -> float:
        raise NotImplementedError

    def evaluate(self, request: Request, car: ElevatorState) -> tuple[float, bool]:
        """(score, capacity feasible) of giving the request to this car."""
        spec = self.building.spec(car.elevator_id)
        old = list(car.stops)
        ins = plan_insertion(old, car.direction, car.next_floor, request.src, request.dst)
        new, k_on, k_off, pos_in_new = apply_insertion(old, ins, request.src, request.dst)
        load = car.load + sum(q.on - q.off for q in new[:k_on + 1])
        feasible = load <= spec.capacity_persons(self.weight)
        return self.score(request, car, spec, old, new, k_on, k_off, pos_in_new), feasible

    def evaluate_in(self, request: Request, car: ElevatorState, state: BuildingState) -> tuple[float, bool]:
        """`evaluate` for a method whose score also depends on the other cars."""
        return self.evaluate(request, car)

    def allocate(self, request: Request, state: BuildingState) -> ElevatorId:
        best, best_cost, fallback, fallback_cost = None, float("inf"), None, float("inf")
        for car in state.cars:                                  # building order
            spec = self.building.spec(car.elevator_id)
            if not (spec.serves(request.src) and spec.serves(request.dst)):
                continue
            cost, feasible = self.evaluate_in(request, car, state)
            if feasible:
                if cost < best_cost - COST_EPS:
                    best, best_cost = car.elevator_id, cost
            elif cost < fallback_cost - COST_EPS:
                fallback, fallback_cost = car.elevator_id, cost
        chosen = best if best is not None else fallback
        if chosen is None:
            raise AllocationError(f"no car serves floors {request.src} and {request.dst}")
        return chosen


class NearestCarAllocator(RouteAllocator):
    """Floors driven along the route until the car stops at src (baseline)."""
    NAME = "nearest_car"

    def score(self, request, car, spec, old, new, k_on, k_off, pos_in_new) -> float:
        dist, prev = 0.0, car.position
        for q in new[:k_on + 1]:
            dist += abs(q.floor - prev)
            prev = q.floor
        return dist


class EtaAllocator(RouteAllocator):
    """Estimated time until the doors open at src (baseline)."""
    NAME = "eta"

    def score(self, request, car, spec, old, new, k_on, k_off, pos_in_new) -> float:
        times = stop_times(spec, car.position, new, request.time_s)
        return times[k_on] + spec.door_open_s - request.time_s


class BestInsertionAllocator(RouteAllocator):
    """Best Insertion with the ETD cost Delta W_e(r) (proposed, ADR-1)."""
    NAME = "best_insertion"

    def score(self, request, car, spec, old, new, k_on, k_off, pos_in_new) -> float:
        return self.cost_parts(request, car, spec, old, new, k_off, pos_in_new)

    @staticmethod
    def cost_parts(request, car, spec, old, new, k_off, pos_in_new) -> float:
        t = request.time_s
        t_old = stop_times(spec, car.position, old, t)
        t_new = stop_times(spec, car.position, new, t)
        cost = t_new[k_off] - t                                   # new passenger
        for k, q in enumerate(old):
            cost += q.off * (t_new[pos_in_new[k]] - t_old[k])     # delay to others
        return cost

    def cost(self, request: Request, car: ElevatorState) -> float:
        return self.evaluate(request, car)[0]


class AllocatorRegistry:
    def __init__(self):
        self._classes: dict[str, type] = {}

    def register(self, cls: type) -> None:
        self._classes[cls.NAME] = cls

    def names(self) -> list[str]:
        return list(self._classes)

    def get(self, name: str, building: Building, passenger_weight_kg: float,
            settings=None) -> Allocator:
        """`settings` (WeightedConfig) reaches only the method that has settings."""
        if name not in self._classes:
            raise KeyError(f"unknown allocation method {name!r}")
        if settings is not None and name == "weighted":
            return self._classes[name](building, passenger_weight_kg, settings)
        return self._classes[name](building, passenger_weight_kg)


BASELINE_METHODS = ("nearest_car", "eta", "best_insertion")    # compared with `weighted` (doc 07)
BOARD_METHODS = (*BASELINE_METHODS, "weighted")                # built in the ESP32 firmware
REGISTRY = AllocatorRegistry()
for _cls in (NearestCarAllocator, EtaAllocator, BestInsertionAllocator):
    REGISTRY.register(_cls)


class AllocationGateway:
    """Calls the target allocator and checks its answer (REQ-67)."""

    def __init__(self, target: Allocator, building: Building):
        self.target = target
        self.building = building
        self.calls = 0

    def allocate(self, request: Request, state: BuildingState) -> ElevatorId:
        self.calls += 1
        e = self.target.allocate(request, state)
        try:
            spec = self.building.spec(e)
        except KeyError:
            raise AllocationError(f"{self.target.name()} returned unknown car {e!r}") from None
        if not (spec.serves(request.src) and spec.serves(request.dst)):
            raise AllocationError(f"car {e} does not serve floors {request.src} and {request.dst}")
        return e


from . import weighted  # noqa: E402,F401  (registers `weighted`; last, because it imports this module)
