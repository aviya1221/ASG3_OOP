"""The `weighted` method (EDD-Allocator, doc 07 ADR-7).

Every insertion position of the request in every car's route is scored with

    P_floor * (pickup - call) + P_cabin * (arrival - pickup)      summed over the car's passengers
    + mu * (route time with the request - route time without it)

and the lowest score wins. The price mu grows with the traffic: mu = load_price * (people
on board or waiting in the whole building) / (number of cars). An almost empty building
has nobody for a longer route to delay; a busy one does. The weights are normalized to sum to 2, so with equal
weights the first line is exactly Delta W in seconds (doc 05). A stop reached at time
T adds T * ((P_floor - P_cabin) * on + P_cabin * off), so the score needs only the
numbers of people who board and leave at each stop: the data of the `alloc` message.

`allow_detour` off keeps the direction rule (doc 05 constraint 7): the request may not
add a single floor of riding away from a target floor. Planned stops never change their
order, and the choice of the car is final.
"""
from __future__ import annotations

from .allocation import COST_EPS, REGISTRY, RouteAllocator, stop_times
from .config import Building, ElevatorSpec, WeightedConfig
from .requests import Request
from .route import (Insertion, PlanStop, apply_insertion, candidate_insertions, plan_insertion,
                    route_ok, wrong_way_floors)
from .state import BuildingState, ElevatorState

# Named settings of doc 07 ADR-7: (floor_weight, cabin_weight, allow_detour)
PRESETS = {
    "balanced": WeightedConfig(0.5, 0.5, True),
    "clear_lobby": WeightedConfig(1.0, 0.6, True),
    "smooth_ride": WeightedConfig(0.6, 1.0, False),
    "classic": WeightedConfig(0.5, 0.5, False),
}


def normalize(floor_weight: float, cabin_weight: float) -> tuple[float, float]:
    """The two weights scaled to sum to 2; only their ratio matters (doc 05)."""
    scale = 2.0 / (floor_weight + cabin_weight)
    return floor_weight * scale, cabin_weight * scale


class WeightedAllocator(RouteAllocator):
    NAME = "weighted"

    def __init__(self, building: Building, passenger_weight_kg: float,
                 settings: WeightedConfig | None = None):
        super().__init__(building, passenger_weight_kg)
        self.settings = settings or WeightedConfig()
        self.p_floor, self.p_cabin = normalize(self.settings.floor_weight, self.settings.cabin_weight)

    def price(self, state: BuildingState) -> float:
        """mu: seconds of score per second of route time added to a car (the same for all cars)."""
        people = sum(c.load + sum(q.on for q in c.stops) for c in state.cars)
        return self.settings.load_price * people / len(state.cars)

    def route_score(self, spec: ElevatorSpec, position: float, stops: list[PlanStop],
                    mu: float) -> float:
        """Weighted time of the car's planned passengers from now on, plus the priced route time."""
        if not stops:
            return 0.0
        times = stop_times(spec, position, stops, 0.0)
        gap, score = self.p_floor - self.p_cabin, 0.0
        for q, at in zip(stops, times):
            score += at * (gap * q.on + self.p_cabin * q.off)
        q = stops[-1]
        end = times[-1] + spec.door_open_s + spec.boarding_mean_s * (q.on + q.off) + spec.door_close_s
        return score + mu * end

    def best(self, request: Request, car: ElevatorState, mu: float) -> tuple[Insertion, float, bool]:
        """Cheapest insertion into this car: (insertion, score, the car has room for the ride).
        The position of the direction rule is tried first, so a tie keeps it."""
        spec = self.building.spec(car.elevator_id)
        cap = spec.capacity_persons(self.weight)
        old = list(car.stops)
        base = self.route_score(spec, car.position, old, mu)
        limit = None if self.settings.allow_detour else wrong_way_floors(car, old)
        first = plan_insertion(old, car.direction, car.next_floor, request.src, request.dst)
        best = None
        for ins in [first, *candidate_insertions(old, request.src, request.dst)]:
            new, k_on, k_off, _ = apply_insertion(old, ins, request.src, request.dst)
            if not route_ok(car, old, new, ins, "free"):
                continue                        # the car cannot drive this order from where it is
            if limit is not None and wrong_way_floors(car, new) > limit + COST_EPS:
                continue                        # direction rule
            feasible = self._peak(car, new, k_on, k_off) <= cap
            if best is not None and best[2] and not feasible:
                continue
            score = self.route_score(spec, car.position, new, mu) - base
            if best is None or feasible != best[2] or score < best[1] - COST_EPS:
                best = (ins, score, feasible)
        return best         # never None: both stops at the end of the route always pass

    @staticmethod
    def _peak(car: ElevatorState, stops: list[PlanStop], k_on: int, k_off: int) -> int:
        """Highest load while the new passenger is on board."""
        load = car.load
        for q in stops[:k_on]:
            load += q.on - q.off
        peak = 0
        for q in stops[k_on:k_off]:
            load += q.on - q.off
            peak = max(peak, load)
        return peak

    def evaluate_in(self, request: Request, car: ElevatorState, state: BuildingState) -> tuple[float, bool]:
        _, score, feasible = self.best(request, car, self.price(state))
        return score, feasible

    def planner(self, car: ElevatorState, request: Request, state: BuildingState) -> Insertion:
        """The stop order the car drives: the insertion scored for the same snapshot."""
        return self.best(request, car, self.price(state))[0]

    planner.needs_building = True       # the engine passes the snapshot the car was chosen with


REGISTRY.register(WeightedAllocator)
