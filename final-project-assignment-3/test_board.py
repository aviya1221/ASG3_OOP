"""The board's code (built as a PC program) must choose exactly as the Python code does."""
import json
import random

import pytest

from bench import BUILDINGS
from board import PROGRAM, BoardError, BoardSim, Program, logged
from ours import OurSim
from test_fast import assert_same
from test_ours import CASES, T_END, passengers

pytestmark = pytest.mark.skipif(not PROGRAM.exists(), reason="build board.exe first (see board.py)")


@pytest.fixture
def link():
    with Program() as program:
        yield program


@pytest.mark.parametrize("b,pattern,load", CASES)
@pytest.mark.parametrize("load_price", (0.0, 0.15))                    # DCS and ours
def test_same_choices_as_python(link, b, pattern, load, load_price):
    a = passengers(b, pattern, load)
    assert_same(logged(OurSim)(BUILDINGS[b], a, T_END, load_price=load_price).run(),
                logged(BoardSim)(BUILDINGS[b], a, T_END, link, load_price=load_price).run())


def ask(link, message):
    line = message if isinstance(message, bytes) else json.dumps(message).encode()
    return json.loads(link.ask(line + b"\n"))


def hello(nlev=11, cars=2):
    table = [float(i) for i in range(nlev)]
    return {"type": "hello", "n": 1, "proto": 1, "nlev": nlev, "cars": cars, "cap": 10, "t_open": 2.0,
            "t_close": 2.0, "t_p": 1.0, "price": 0.15, "tf": table, "ds": table}


IDLE_CAR = [0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]


def choose(cars, **changes):
    return {"type": "choose", "n": 2, "now": 5.0, "src": 0, "dst": 4, "not": -1, "cars": cars, **changes}


def test_the_same_message_gives_the_same_answer(link):
    ask(link, hello())
    message = choose([IDLE_CAR, IDLE_CAR])
    assert ask(link, message) == ask(link, message) == {"type": "result", "n": 2, "car": 0}
    assert ask(link, choose([IDLE_CAR, IDLE_CAR], **{"not": 0}))["car"] == 1


def busy_car(pickups):
    """A car with `pickups` pickups, each with people to all 10 other floors: 11 items for each."""
    car = [0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, pickups, 0]
    for floor in range(pickups):
        car += [floor, 1, 10, 10] + [x for g in range(11) if g != floor for x in (g, 1)]
    return car


def test_too_many_stops_is_an_error_and_not_a_wrong_car(link):
    ask(link, hello())
    # the tables hold 128 items and 2 are kept for the new passenger: 11 pickups are 121
    assert ask(link, choose([busy_car(11), IDLE_CAR]))["type"] == "result"
    over = busy_car(11)
    over[10] = 12
    over += [0, -1, 10, 10] + [x for g in range(1, 11) for x in (g, 1)]
    assert ask(link, choose([over, IDLE_CAR]))["reason"] == "too_many_stops"
    assert ask(link, choose([IDLE_CAR, IDLE_CAR]))["car"] == 0         # and it goes on working


@pytest.mark.parametrize("message,reason", [
    (choose([IDLE_CAR, IDLE_CAR]), "no_hello"), (hello(cars=9), "building_too_large"),
    (hello(nlev=65), "bad_message"), ({**hello(), "proto": 2}, "bad_message"), (b"{", "bad_message"),
    (b"x" * 5000, "too_long")])
def test_errors(link, message, reason):
    assert ask(link, message)["reason"] == reason


@pytest.mark.parametrize("cars,changes", [
    ([IDLE_CAR], {}), ([IDLE_CAR] * 3, {}), ([IDLE_CAR] * 2, {"dst": 11}), ([IDLE_CAR] * 2, {"dst": 0}),
    ([IDLE_CAR, [0.0, 0.0, 1, 0, 1, 0, 5, 5, 0, 0, 0, 0]], {})])        # moving, already at its target
def test_an_impossible_state_is_refused(link, cars, changes):
    ask(link, hello())
    assert ask(link, choose(cars, **changes))["reason"] == "bad_message"


def test_damaged_messages_never_stop_the_program(link):
    rng = random.Random(1)
    ask(link, hello())
    good = json.dumps(choose([busy_car(3), IDLE_CAR])).encode()
    for _ in range(3000):
        line = bytearray(good)
        for _ in range(rng.randint(1, 4)):
            line[rng.randrange(len(line))] = rng.choice(b'0123456789-,[]{}":e. ')
        assert ask(link, bytes(line))["type"] in ("result", "error")
    assert ask(link, good)["type"] == "result"


def test_a_wrong_reply_stops_the_run():
    class Silent:
        def ask(self, line):
            return b""
    with pytest.raises(BoardError):
        BoardSim(BUILDINGS[0], passengers(0, "lunch", 0.5), T_END, Silent())
