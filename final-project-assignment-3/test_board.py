"""The board's code (built as a PC program) must choose exactly as the Python code does."""
import json
import random
import socket
import threading

import pytest

import board
from bench import BUILDINGS
from board import PROGRAM, Board, BoardError, BoardSim, Program, logged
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


class NetworkBoard(threading.Thread):
    """The program behind a TCP port, like the ESP32. Every `drop`-th question is lost: the
    connection closes without an answer, and the program restarts, so it has forgotten hello."""
    def __init__(self, drop):
        super().__init__(daemon=True)
        self.drop, self.asked = drop, 0
        self.server = socket.create_server(("127.0.0.1", 0))
        self.address = "127.0.0.1:%d" % self.server.getsockname()[1]

    def run(self):
        while True:
            try:
                connection, _ = self.server.accept()
            except OSError:
                return
            with connection, connection.makefile("rb") as lines, Program() as program:
                for line in lines:
                    self.asked += 1
                    if self.asked % self.drop == 0:
                        break
                    connection.sendall(program.ask(line))


def test_a_lost_connection_does_not_change_the_run():
    a = passengers(0, "lunch", 0.5)
    server = NetworkBoard(drop=50)
    server.start()
    with Board(server.address, pause=0.0) as link:
        sim = logged(BoardSim)(BUILDINGS[0], a, T_END, link, load_price=0.15).run()
        assert link.repeated > 3
    server.server.close()
    assert_same(logged(OurSim)(BUILDINGS[0], a, T_END, load_price=0.15).run(), sim)
    assert [(x["passenger"], x["car"]) for x in sim.log] == sim.choices


def test_no_board_is_a_clear_error():
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    with pytest.raises(BoardError, match="no reply"):
        Board(f"127.0.0.1:{port}", timeout=0.2, tries=2, pause=0.0).ask(b"{}\n")


class TimedProgram(Program):
    """Answers like the ESP32: with the time of the calculation."""
    repeated = 0

    def ask(self, line):
        return super().ask(line).replace(b"}", b',"us":1000}')


def test_the_buildings_go_on_where_they_stopped(tmp_path, monkeypatch):
    jobs = [((10, 3, "lunch", 0.5), 0, price) for price in (0.0, 0.15)]
    path = tmp_path / "buildings.csv"
    with TimedProgram() as link:
        monkeypatch.setattr(board, "building_jobs", lambda: jobs[:1])
        first = board.buildings_board(link, path)
        monkeypatch.setattr(board, "building_jobs", lambda: jobs)
        rows = board.buildings_board(link, path)
        asked = path.read_bytes()
        assert board.buildings_board(link, path) == rows and path.read_bytes() == asked
    assert rows[:1] == first and [r["price"] for r in rows] == [0.0, 0.15]
    assert board.report(rows)
    assert not board.report([{**rows[0], "different": 1.0}, rows[1]])
