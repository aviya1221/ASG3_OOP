"""Checks of the Dynamic Zoning rule. Separate passenger streams (key 9999) only."""
import math

import pytest

from bench import BUILDINGS
from liftsim import rtt_uppeak
from test_ours import T_END, assert_everyone_leaves_at_the_target, passengers
from zoning import BETWEEN_ZONES, PEAKS, ZoningSim, find_zones, round_trip_time

B1 = BUILDINGS[0]
EQUAL = (0,) + (1,) * B1.floors


@pytest.mark.parametrize("b", BUILDINGS, ids=lambda b: b.name)
def test_equations_2_to_4_against_liftsim(b):
    """One zone over the whole building is the classical round trip, which liftsim has too."""
    ours = round_trip_time(b, 0, b.floors, "uppeak", (0,) + (1,) * b.floors)
    assert ours == pytest.approx(rtt_uppeak(b, 0.8 * b.rated)["RTT"])


def test_uppeak_by_hand():
    """B1, floors 7-10: P = 10.4, t_v = 2.25, t_s = 4.35 - 2.25 + 5 = 7.1."""
    highest = 10 - (0.25 ** 10.4 + 0.5 ** 10.4 + 0.75 ** 10.4)
    stops = 4 - 4 * 0.75 ** 10.4
    assert round_trip_time(B1, 6, 10, "uppeak", EQUAL) == pytest.approx(
        2 * highest * 2.25 + (stops + 1) * 7.1 + 2 * 10.4 * 1.2)


def test_downpeak_by_hand():
    """Equation 5: the highest floor is the top of the zone, 3/4 of the stops, full car."""
    stops = 0.75 * (4 - 4 * 0.75 ** 13)
    assert round_trip_time(B1, 6, 10, "downpeak", EQUAL) == pytest.approx(
        2 * 10 * 2.25 + (stops + 1) * 7.1 + 2 * 13 * 1.2)


def test_unequal_demand_by_hand():
    """Floors 1-2 with demand 3 and 1."""
    demand = (0, 3, 1) + (1,) * 8
    highest, stops = 2 - 0.75 ** 10.4, 2 - 0.25 ** 10.4 - 0.75 ** 10.4
    assert round_trip_time(B1, 0, 2, "uppeak", demand) == pytest.approx(
        2 * highest * 2.25 + (stops + 1) * 7.1 + 2 * 10.4 * 1.2)


@pytest.mark.parametrize("pattern", PEAKS)
@pytest.mark.parametrize("b", BUILDINGS, ids=lambda b: b.name)
def test_zones_cover_every_floor_once(b, pattern):
    zones = find_zones(b, pattern)
    assert len(zones) == b.cars
    assert [f for first, last in zones for f in range(first, last + 1)] == list(range(1, b.floors + 1))


@pytest.mark.parametrize("pattern", PEAKS)
@pytest.mark.parametrize("b", BUILDINGS, ids=lambda b: b.name)
def test_no_neighbouring_division_is_better(b, pattern):
    demand = (0,) + (1,) * b.floors

    def score(ends):
        return sum(round_trip_time(b, a, e, pattern, demand) ** 4 for a, e in zip((0,) + ends, ends))

    ends = tuple(last for _, last in find_zones(b, pattern))
    for i in range(len(ends) - 1):
        for step in (-1, 1):
            other = ends[:i] + (ends[i] + step,) + ends[i + 1:]
            if all(x < y for x, y in zip((0,) + other, other)):
                assert score(other) >= score(ends)


def test_no_zones_at_lunch():
    with pytest.raises(ValueError):
        find_zones(B1, "lunch")


@pytest.mark.parametrize("rule", BETWEEN_ZONES)
@pytest.mark.parametrize("pattern", PEAKS)
@pytest.mark.parametrize("b", range(3))
def test_passengers_ride_with_the_car_of_their_zone(b, pattern, rule):
    a = passengers(b, pattern, 1.3)             # overload, so some cars are full
    s = ZoningSim(BUILDINGS[b], a, T_END, pattern, rule, debug=True).run()
    zone = {0: None, **s.car_of_floor}
    between = 0
    for p, car in enumerate(s.pcar):
        src, dst = zone[s.ao[p]], zone[s.ad[p]]
        if src is None or dst is None or src == dst:
            assert car == (dst if src is None else src)
        else:
            between += 1
            assert car in {"origin": (src,), "destination": (dst,), "faster": (src, dst)}[rule]
    assert between > 0
    assert max(entry[5] for entry in s.blog) <= s.cap
    assert_everyone_leaves_at_the_target(s)


def test_left_behind_passengers_wait_and_are_served():
    a = passengers(0, "uppeak", 1.3)
    s = ZoningSim(B1, a, T_END, "uppeak", "destination")
    again = []
    give = s._give_pickup
    s._give_pickup = lambda i, c: (again.append((i, c.i)), give(i, c))
    s.run()
    cars = {}
    for i, c in again:
        cars.setdefault(i, []).append(c)
    waited = {i for i, c in cars.items() if len(c) > 1}
    assert waited                                           # it happens in overload
    assert all(len(set(c)) == 1 for c in cars.values())     # always the same car
    assert any(not math.isnan(s.board_t[i]) for i in waited)


def test_faster_avoids_a_car_that_would_be_full():
    """Car 0 would arrive first; it is chosen only when it has room."""
    s = ZoningSim(B1, passengers(0, "uppeak", 0.5), T_END, "uppeak", "faster")
    i = next(p for p in range(len(s.ao)) if s.ao[p] and s.ad[p]
             and {s.car_of_floor[s.ao[p]], s.car_of_floor[s.ad[p]]} == {0, 1})
    for load, expected in ((s.cap, 0), (s.cap + 1, 1), (None, 1)):
        s._plan = lambda c, extra: ({("xd", s.ad[i]): 50.0 + 10 * c.i}, {}, load if c.i == 0 else 1)
        assert s._alloc_dcs(i)[0].i == expected


@pytest.mark.parametrize("rule", BETWEEN_ZONES)
def test_left_behind_between_zones(rule):
    """Under "faster" the other permitted car takes over; every other passenger keeps the car."""
    s = ZoningSim(B1, passengers(0, "downpeak", 1.3), T_END, "downpeak", rule)
    changed = 0
    allocate = s._alloc_dcs

    def checked(i, exclude=-1):
        nonlocal changed
        car, load = allocate(i, exclude)
        if exclude >= 0:
            two = {s.car_of_floor.get(s.ao[i]), s.car_of_floor.get(s.ad[i])}     # None is the lobby
            if rule == "faster" and None not in two and len(two) == 2:
                assert {car.i, exclude} == two
                changed += 1
            else:
                assert car.i == exclude
        return car, load

    s._alloc_dcs = checked
    s.run()
    assert (changed > 0) == (rule == "faster")
