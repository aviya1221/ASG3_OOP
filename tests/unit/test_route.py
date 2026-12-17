"""Route model = the class diagram's StopList (ElevatorCar.stops + route.py), doc 07."""
from app.elevator_sim.route import (Insertion, PlanStop, apply_insertion, next_stoppable_floor,
                                    plan_insertion, split_sweeps, travel_direction)


def S(*fd):
    return [PlanStop(f, d, 0, 0) for f, d in fd]


def test_travel_direction():
    assert travel_direction(3.0, []) == 0
    assert travel_direction(3.0, S((7, 1))) == 1
    assert travel_direction(3.0, S((1, -1))) == -1
    assert travel_direction(3.0, S((3, -1))) == -1        # at the stop: the stop's direction


def test_next_stoppable_floor():
    assert next_stoppable_floor(2.4, 0.0, 1, 1.0) == 2            # at rest: nearest floor
    assert next_stoppable_floor(2.0, 2.0, 1, 1.0) == 4            # needs 2 floors to brake
    assert next_stoppable_floor(5.5, 1.0, -1, 1.0) == 5           # 0.5 floor to brake
    assert next_stoppable_floor(5.0, 1.0, 0, 1.0) == 5


def test_split_sweeps():
    stops = S((5, 1), (8, 1), (6, -1), (2, -1), (1, 1), (3, 1))
    assert split_sweeps(stops, 1) == (2, 4)
    assert split_sweeps(S((5, 1), (8, 1), (2, 1)), 1) == (2, 2)   # sweep 3 right after sweep 1


def test_idle_car_takes_request_alone():
    assert plan_insertion([], 0, 3, 3, 8) == Insertion(0, False, 1, False)


def test_same_direction_ahead_goes_into_sweep_1_in_travel_order():
    stops = S((7, 1))
    ins = plan_insertion(stops, 1, 2, 4, 9)        # pickup 4 before 7, drop-off 9 after 7
    assert ins == Insertion(0, False, 2, False)
    new, k_on, k_off, pos = apply_insertion(stops, ins, 4, 9)
    assert [(q.floor, q.dir, q.on, q.off) for q in new] == [(4, 1, 1, 0), (7, 1, 0, 0), (9, 1, 0, 1)]
    assert (k_on, k_off, pos) == (0, 2, [1])


def test_join_same_floor_and_direction():
    stops = S((4, 1), (7, 1))
    ins = plan_insertion(stops, 1, 2, 4, 7)
    assert ins == Insertion(0, True, 1, True)
    new, *_ = apply_insertion(stops, ins, 4, 7)
    assert len(new) == 2 and (new[0].on, new[1].off) == (1, 1)


def test_opposite_direction_goes_into_sweep_2():
    stops = S((7, 1))
    ins = plan_insertion(stops, 1, 2, 6, 1)         # down request while going up
    assert ins.i_on == 1                            # after the up sweep
    new, *_ = apply_insertion(stops, ins, 6, 1)
    assert [(q.floor, q.dir) for q in new] == [(7, 1), (6, -1), (1, -1)]


def test_same_direction_behind_goes_into_sweep_3():
    stops = S((7, 1), (3, -1))
    ins = plan_insertion(stops, 1, 5, 2, 4)          # up request behind g = 5
    new, *_ = apply_insertion(stops, ins, 2, 4)
    assert [(q.floor, q.dir) for q in new] == [(7, 1), (3, -1), (2, 1), (4, 1)]


def test_insert_only_never_reorders_existing_stops():
    stops = S((5, 1), (8, 1), (6, -1), (2, -1))
    for src, dst in ((3, 9), (9, 0), (7, 4), (1, 3), (6, 7)):
        ins = plan_insertion(stops, 1, 4, src, dst)
        new, k_on, k_off, pos = apply_insertion(stops, ins, src, dst)
        assert [new[i].floor for i in pos] == [s.floor for s in stops]
        assert k_on < k_off and new[k_on].floor == src and new[k_off].floor == dst
