"""Dynamic Zoning (W.L. Chan, A.T.P. So, K.C. Lam) inside the benchmark's simulator.

Every car serves the lobby and one group of neighbouring floors (its zone). The zones
minimise the sum of RTT_j ** 4 (equation 1), where RTT_j is the round-trip time of car j.
Equation numbers below are those of the paper. What the paper leaves open, and how we
filled it in, is listed in notes/experiment-assumptions.md.
"""
from functools import lru_cache
from itertools import combinations

from bench import BUILDINGS, Sim
from liftsim import flight_time_table

PEAKS = ("uppeak", "downpeak")
BETWEEN_ZONES = ("origin", "destination", "faster")


def round_trip_time(building, below, top, pattern, demand):
    """RTT of a car that serves floors below+1 .. top (equations 2 to 5).
    demand[k] is the demand of floor k (demand[0], the lobby, is not used)."""
    floors = range(below + 1, top + 1)
    total = sum(demand[k] for k in floors)                              # U_j
    persons = (0.8 if pattern == "uppeak" else 1.0) * building.rated    # P: 80 % or 100 % of capacity

    stops = len(floors) - sum((1 - demand[k] / total) ** persons for k in floors)       # (4)
    if pattern == "uppeak":
        highest = top - sum((sum(demand[below + 1:k + 1]) / total) ** persons
                            for k in range(below + 1, top))                             # (3)
    else:
        highest, stops = top, 0.75 * stops                                              # (5)

    t_v = building.h / building.v                                       # one floor at full speed
    one_floor = flight_time_table(building)[0][1]
    t_s = one_floor - t_v + building.t_open + building.t_close          # time lost per stop
    return 2 * highest * t_v + (stops + 1) * t_s + 2 * persons * building.t_p           # (2)


@lru_cache(maxsize=None)
def find_zones(building, pattern, demand=None):
    """The best division as [(first floor, last floor), ...], one zone per car, lowest first.
    Every possible division is checked. Without `demand`, all floors are equal."""
    if pattern not in PEAKS:
        raise ValueError(f"the paper defines no zones for {pattern!r}")
    n = building.floors
    demand = demand or (0,) + (1,) * n
    rtt4 = {(a, b): round_trip_time(building, a, b, pattern, demand) ** 4
            for a in range(n) for b in range(a + 1, n + 1)}
    best = min((sum(rtt4[z] for z in zip((0,) + c, c + (n,))), c)
               for c in combinations(range(1, n), building.cars - 1))[1]                # (1)
    return tuple((a + 1, b) for a, b in zip((0,) + best, best + (n,)))


class ZoningSim(Sim):
    """The passenger's floor decides the car. The state of the cars matters only for passengers
    between two zones under the rule "faster"."""

    def __init__(self, building, arrivals, t_end, pattern, between_zones, **options):
        if between_zones not in BETWEEN_ZONES:
            raise ValueError(between_zones)
        super().__init__(building, "DCS", arrivals, t_end, **options)
        self.between_zones = between_zones
        self.zones = find_zones(building, pattern)
        self.car_of_floor = {f: car for car, (first, last) in enumerate(self.zones)
                             for f in range(first, last + 1)}

    def _alloc_dcs(self, i, exclude=-1):
        src, dst = self.ao[i], self.ad[i]
        if exclude >= 0:                        # left behind by a full car
            if self.between_zones == "faster" and src and dst:
                for car in (self.car_of_floor[src], self.car_of_floor[dst]):
                    if car != exclude:          # the other car that may take this passenger
                        return self.cars[car], None
            return self.cars[exclude], None     # no other car may: wait for the same one
        if src == 0:
            car = self.car_of_floor[dst]
        elif dst == 0:
            car = self.car_of_floor[src]
        else:                                   # between two upper floors: not in the paper
            origin, destination = self.car_of_floor[src], self.car_of_floor[dst]
            if self.between_zones == "origin":
                car = origin
            elif self.between_zones == "destination":
                car = destination
            else:
                car = min(origin, destination, key=lambda c: self._arrival(self.cars[c], i))
        return self.cars[car], None

    def _arrival(self, c, i):
        """Estimated time at which passenger i reaches the target floor with car c. A car that
        would be full costs 600 s more, as in the benchmark's DCS and in ours.py."""
        src, dst = self.ao[i], self.ad[i]
        plan, _, load = self._plan(c, (src, 1 if dst > src else -1, 1, {dst: 1}, self.size[i]))
        full = load is None or load > self.cap
        return plan.get(("xd", dst), float("inf")) + (600.0 if full else 0.0)


if __name__ == "__main__":
    equal = lambda b: (0,) + (1,) * b.floors
    for b in BUILDINGS:
        for pattern in PEAKS:
            zones = find_zones(b, pattern)
            print(b.name, f"{pattern:9}", "  ".join(
                f"{first}-{last} ({round_trip_time(b, first - 1, last, pattern, equal(b)):.0f} s)"
                for first, last in zones))
