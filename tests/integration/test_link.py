"""ESP32 link without the board (S11): LinkClient, transports, the PC copy of
AllocationService, and the firmware's C++ core built for the PC (TC-006, TC-039,
TC-041..TC-044, NFR-03 parity). Board cases (TC-040, TC-045) are in test_run.py."""
import json
import logging

import pytest

from app.elevator_sim.allocation import BOARD_METHODS, REGISTRY, LinkError
from app.elevator_sim.link import (MAX_LINE, AllocationService, LinkClient, LoopbackTransport,
                                   ProcessTransport, Transport, WifiTransport, encode)
from app.elevator_sim.parity import HOST_BUILD, check_run, check_scenarios
from app.elevator_sim.route import PlanStop
from app.elevator_sim.run import RunController
from app.elevator_sim.state import BuildingState, ElevatorState
from app.elevator_sim.weighted import PRESETS
from tests.helpers import B2_PATH, B20_PATH, load, reqs

needs_host = pytest.mark.skipif(not HOST_BUILD.exists(),
                                reason="C++ core not built for the PC (firmware/README.md)")


def _run_file(tmp_path, transport="loopback", timeout_ms=1000, retries=3, n=20, sim=B2_PATH,
              allocator=None):
    req = tmp_path / "requests.csv"
    rows = ["request_id,time_s,src,dst"]
    for i in range(1, n + 1):
        src = (i * 3) % 10
        dst = (src + 1 + i % 8) % 10
        rows.append(f"R{i},{2.0 * i},{src},{dst}")
    req.write_text("\n".join(rows) + "\n")
    data = {"schema_version": "1.0", "simulation_config": str(sim), "requests_file": str(req),
            "simulation": {"time_step_s": 0.1, "passenger_weight_kg": 75},
            "allocator": allocator or {"method": "best_insertion"},
            "esp32": {"enabled": True, "transport": transport, "timeout_ms": timeout_ms,
                      "max_retries": retries},
            "output_dir": str(tmp_path / "results")}
    p = tmp_path / "hil.json"
    p.write_text(json.dumps(data))
    return p


def _b20_state(t=10.0):
    stops = (PlanStop(5, 1, 0, 1), PlanStop(9, 1, 2, 0), PlanStop(3, -1, 0, 2))
    cars = (ElevatorState("E1", 2.5, 3, 1, 3, stops),
            ElevatorState("E2", 0.0, 0, 0, 0, ()),
            ElevatorState("E3", 15.0, 15, -1, 1, (PlanStop(10, -1, 0, 1),)),
            ElevatorState("E4", 19.0, 19, 0, 0, ()))
    return BuildingState(t, cars)


class Tap(Transport):
    """Wraps a transport and records every line in both directions."""

    def __init__(self, inner):
        self.inner, self.sent, self.got = inner, [], []

    def open(self):
        self.inner.open()

    def send_line(self, line):
        self.sent.append(line)
        self.inner.send_line(line)

    def receive_line(self, timeout_s):
        line = self.inner.receive_line(timeout_s)
        if line is not None:
            self.got.append(line)
        return line


class Scripted(Transport):
    """Fake board: answers hello with ready; for alloc lines, `script(k, msg)`
    returns the reply line(s) for the k-th alloc line sent (0-based), or raises."""

    def __init__(self, script, method="best_insertion", open_fails_after=None):
        self.script, self.method = script, method
        self.sent, self.queue, self.opens, self.k = [], [], 0, 0
        self.open_fails_after = open_fails_after

    def open(self):
        self.opens += 1
        if self.open_fails_after is not None and self.opens > self.open_fails_after:
            raise ConnectionError("board gone")

    def send_line(self, line):
        self.sent.append(line)
        msg = json.loads(line)
        if msg["type"] == "hello":
            self.queue.append(encode({"type": "ready", "n": msg["n"], "fw": "fake", "method": self.method}))
            return
        k, self.k = self.k, self.k + 1
        replies = self.script(k, msg)
        self.queue += replies if isinstance(replies, list) else ([replies] if replies else [])

    def receive_line(self, timeout_s):
        return self.queue.pop(0) if self.queue else None


def _client(transport, building=None, timeout_ms=200, retries=3):
    b = building or load(B20_PATH)
    c = LinkClient(transport, b, 75.0, timeout_ms, retries)
    c.open("best_insertion")
    return c


def _result(msg, eid="E1"):
    return encode({"type": "result", "n": msg["n"], "elevator_id": eid})


# --- TC-006 ---------------------------------------------------------------------
def test_tc006_hil_sends_every_allocation_to_the_link(tmp_path):
    controller = RunController()
    result, summary, csv_path, _ = controller.run(str(_run_file(tmp_path)))
    service = controller.link.transport.service
    allocs = [json.loads(x) for x in service.received if json.loads(x)["type"] == "alloc"]
    answers = {json.loads(a)["n"]: json.loads(a)["elevator_id"] for a in service.answers
               if json.loads(a)["type"] == "result"}
    assert isinstance(controller.link, LinkClient) and len(allocs) == len(result.requests) == 20
    assign = {p.request.request_id: p.elevator_id for p in result.passengers}
    for m in allocs:
        assert assign[m["req"]["id"]] == answers[m["n"]]
    assert not result.stopped_early and summary["passengers"] == 20


def test_tc006_hil_loopback_output_equals_pc_only(tmp_path):
    """NFR-03 through the PC copy of the firmware (rollout step 3)."""
    ok, report = check_run(str(_run_file(tmp_path, n=20)))
    assert ok, report


@pytest.mark.parametrize("floor,cabin,detour", [(0.5, 0.5, True), (0.6, 1.0, False)])
def test_tc006_hil_weighted_keeps_the_stop_order_of_the_pc(tmp_path, floor, cabin, detour):
    """The board only chooses the car; the stop order comes from the PC's `weighted`."""
    ok, report = check_run(str(_run_file(tmp_path, n=40, allocator={
        "method": "weighted", "floor_weight": floor, "cabin_weight": cabin,
        "allow_detour": detour, "load_price": 0.25})))
    assert ok, report


# --- TC-039 ---------------------------------------------------------------------
def test_tc039_hello_carries_the_settings_of_weighted():
    tap = Tap(LoopbackTransport())
    client = LinkClient(tap, load(B20_PATH), 75.0, 200, 3, PRESETS["smooth_ride"])
    client.open("weighted")
    assert json.loads(tap.sent[0])["weighted"] == {"floor_weight": 0.6, "cabin_weight": 1.0,
                                                   "allow_detour": False, "load_price": 0.25}
    r, state = reqs((1, 10.0, 0, 12))[0], _b20_state()
    pc = REGISTRY.get("weighted", load(B20_PATH), 75.0, PRESETS["smooth_ride"])
    assert client.allocate(r, state) == pc.allocate(r, state)


def test_tc039_messages_carry_request_and_state():
    tap = Tap(LoopbackTransport())
    client = _client(tap)
    state = _b20_state()
    r = reqs((1, 10.0, 0, 12))[0]
    e = client.allocate(r, state)
    hello, alloc = (json.loads(x) for x in tap.sent)
    ready, result = (json.loads(x) for x in tap.got)
    assert hello["type"] == "hello" and hello["proto"] == 3 and "weighted" not in hello and ready["type"] == "ready"
    assert [c["id"] for c in hello["cars"]] == ["E1", "E2", "E3", "E4"]
    assert alloc["type"] == "alloc" and alloc["n"] == 1
    assert alloc["req"] == {"id": "R1", "t": 10.0, "src": 0, "dst": 12}
    assert alloc["cars"] == state.to_message()
    assert len(tap.sent[1].encode()) + 1 <= MAX_LINE
    assert result == {"type": "result", "n": 1, "elevator_id": e} and e in {"E1", "E2", "E3", "E4"}
    assert e == REGISTRY.get("best_insertion", load(B20_PATH), 75.0).allocate(r, state)


def test_tc039_transport_contract_wifi_round_trip_and_timeout():
    import socket
    import threading
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def echo():
        conn, _ = server.accept()
        data = conn.recv(100)
        conn.sendall(data[:2])          # a line split over two TCP segments
        conn.sendall(data[2:])
        conn.recv(100)
        conn.close()

    threading.Thread(target=echo, daemon=True).start()
    t = WifiTransport(f"127.0.0.1:{server.getsockname()[1]}")
    t.open()
    t.send_line('{"a":1}')
    assert t.receive_line(2.0) == '{"a":1}'
    assert t.receive_line(0.05) is None
    t.send_line("x")
    with pytest.raises(ConnectionError):
        t.receive_line(2.0)
    t.close()
    server.close()


# --- TC-041..TC-043 -----------------------------------------------------------------
def test_tc041_timeout_resends_same_line_and_logs(caplog):
    fake = Scripted(lambda k, m: None if k == 0 else _result(m))
    client = _client(fake)
    with caplog.at_level(logging.WARNING, "elevator_sim.link"):
        assert client.allocate(reqs((1, 0.0, 0, 5))[0], _b20_state(0.0)) == "E1"
    allocs = [x for x in fake.sent if '"alloc"' in x]
    assert len(allocs) == 2 and allocs[0] == allocs[1]
    timeouts = [r for r in caplog.records if "timeout" in r.getMessage()]
    assert len(timeouts) == 1 and "R1" in timeouts[0].getMessage()


def test_tc042_retries_used_up_stop_the_run(tmp_path, caplog):
    fake = Scripted(lambda k, m: None)
    controller = RunController()
    with caplog.at_level(logging.WARNING, "elevator_sim.link"):
        result, summary, csv_path, summary_path = controller.run(
            str(_run_file(tmp_path, timeout_ms=100, retries=3, n=3)), transport=fake)
    assert result.stopped_early and "R1" in result.error
    assert len([x for x in fake.sent if '"alloc"' in x]) == 4            # 1 send + 3 resends
    assert len([r for r in caplog.records if "timeout" in r.getMessage()]) == 4
    assert summary_path.exists() and csv_path.read_text().splitlines()[1:] == []


def test_tc042_cli_exit_code_and_message(tmp_path, monkeypatch, capsys):
    from app.elevator_sim import run as run_module
    real = RunController.run
    monkeypatch.setattr(RunController, "run",
                        lambda self, *a, **k: real(self, *a, transport=Scripted(lambda i, m: None), **k))
    assert run_module.main([str(_run_file(tmp_path, timeout_ms=50, retries=1, n=2))]) == 1
    assert "no valid reply" in capsys.readouterr().err


def test_tc043_unknown_id_is_a_failed_try_and_wrong_n_is_dropped(caplog):
    fake = Scripted(lambda k, m: _result(m, "E99") if k == 0 else _result(m, "E2"))
    client = _client(fake)
    with caplog.at_level(logging.ERROR, "elevator_sim.link"):
        assert client.allocate(reqs((1, 0.0, 0, 5))[0], _b20_state(0.0)) == "E2"
    assert client.rejected == 1 and client.resends == 1
    assert any("E99" in r.getMessage() for r in caplog.records)

    other = Scripted(lambda k, m: [encode({"type": "result", "n": m["n"] + 7, "elevator_id": "E3"}),
                                   _result(m, "E4")])
    client2 = _client(other)
    assert client2.allocate(reqs((1, 0.0, 0, 5))[0], _b20_state(0.0)) == "E4"
    assert client2.resends == 0 and client2.rejected == 0

    too_long = AllocationService().handle_line("x" * MAX_LINE)
    assert json.loads(too_long) == {"type": "error", "n": -1, "reason": "too_long"}


def test_tc043_error_reply_counts_as_failed_try():
    fake = Scripted(lambda k, m: encode({"type": "error", "n": m["n"], "reason": "bad_message"})
                    if k == 0 else _result(m, "E3"))
    client = _client(fake)
    assert client.allocate(reqs((1, 0.0, 0, 5))[0], _b20_state(0.0)) == "E3"
    assert client.rejected == 1


# --- TC-044 ---------------------------------------------------------------------
class _Drop:
    """Script: the 6th alloc line (k = 5) finds the link lost once."""

    def __init__(self):
        self.dropped = False

    def __call__(self, k, m):
        if k == 5 and not self.dropped:
            self.dropped = True
            raise ConnectionError("link lost")
        return _result(m)


def test_tc044_lost_link_reconnected_once():
    fake = Scripted(_Drop())
    client = _client(fake)
    for r in reqs(*[(i, float(i), 0, 5) for i in range(1, 11)]):
        assert client.allocate(r, _b20_state(r.time_s)) == "E1"
    hellos = [x for x in fake.sent if '"hello"' in x]
    allocs = [json.loads(x) for x in fake.sent if '"alloc"' in x]
    assert fake.opens == 2 and len(hellos) == 2 and client.reconnects == 1
    assert [a["req"]["id"] for a in allocs].count("R6") == 2 and len(allocs) == 11


def test_tc044_link_lost_and_reconnect_fails_stops():
    fake = Scripted(_Drop(), open_fails_after=1)
    client = _client(fake)
    with pytest.raises(LinkError, match="reconnect failed"):
        for r in reqs(*[(i, float(i), 0, 5) for i in range(1, 11)]):
            client.allocate(r, _b20_state(r.time_s))


# --- AllocationService (PC copy) and the C++ core -----------------------------------
HELLO = encode({"type": "hello", "n": 0, "proto": 3, "method": "best_insertion", "lobby": 0,
                "cars": [{"id": "E1", "floors": [0, 1, 2, 3], "v": 1.0, "a": 0.5, "t_open": 2.0,
                          "t_close": 2.0, "t_board": 1.2, "cap": 8}]})
ALLOC = encode({"type": "alloc", "n": 1, "req": {"id": "R1", "t": 3.5, "src": 0, "dst": 3},
                "cars": [{"id": "E1", "pos": 2.0, "next": 2, "dir": 0, "load": 0, "stops": []}]})
SETTINGS = '"weighted":{"floor_weight":1,"cabin_weight":0.6,"allow_detour":false,"load_price":0.25}'
HELLO_W = HELLO.replace("best_insertion", "weighted")[:-1] + "," + SETTINGS + "}"
SERVICE_CASES = [  # (lines sent in order, expected reply of the last one)
    ([ALLOC], {"type": "error", "n": 1, "reason": "no_hello"}),
    ([HELLO], {"type": "ready", "n": 0, "fw": "0.2.0", "method": "best_insertion"}),
    ([HELLO, ALLOC], {"type": "result", "n": 1, "elevator_id": "E1"}),
    ([HELLO, ALLOC, ALLOC], {"type": "result", "n": 1, "elevator_id": "E1"}),   # resend
    (["not json"], {"type": "error", "n": -1, "reason": "bad_message"}),
    (['{"type":"alloc"}'], {"type": "error", "n": -1, "reason": "bad_message"}),
    (['{"type":"ping","n":4}'], {"type": "error", "n": 4, "reason": "bad_message"}),
    ([HELLO.replace('"proto":3', '"proto":2')], {"type": "error", "n": 0, "reason": "bad_message"}),
    ([HELLO.replace("best_insertion", "random")], {"type": "error", "n": 0, "reason": "unknown_method"}),
    ([HELLO, HELLO.replace("best_insertion", "random"), ALLOC],
     {"type": "error", "n": 1, "reason": "no_hello"}),
    ([HELLO, ALLOC.replace('"E1","pos"', '"E7","pos"')], {"type": "error", "n": 1, "reason": "bad_message"}),
    ([HELLO, ALLOC.replace('"dst":3', '"dst":9')], {"type": "error", "n": 1, "reason": "bad_message"}),
    ([HELLO_W], {"type": "ready", "n": 0, "fw": "0.2.0", "method": "weighted"}),
    ([HELLO_W, ALLOC], {"type": "result", "n": 1, "elevator_id": "E1"}),
    ([HELLO.replace("best_insertion", "weighted")],                               # no settings
     {"type": "error", "n": 0, "reason": "bad_message"}),
    ([HELLO_W.replace('"floor_weight":1', '"floor_weight":0')], {"type": "error", "n": 0, "reason": "bad_message"}),
    ([HELLO_W.replace(',"load_price":0.25', "")], {"type": "error", "n": 0, "reason": "bad_message"}),
    (["x" * MAX_LINE], {"type": "error", "n": -1, "reason": "too_long"}),
]


@pytest.mark.parametrize("lines,expected", SERVICE_CASES)
def test_service_handle_line(lines, expected):
    service = AllocationService()
    for line in lines:
        reply = service.handle_line(line)
    assert json.loads(reply) == expected


@needs_host
@pytest.mark.parametrize("lines,expected", SERVICE_CASES)
def test_cpp_core_same_replies_as_pc_copy(lines, expected):
    t = ProcessTransport([str(HOST_BUILD)])
    t.open()
    try:
        for line in lines:
            t.send_line(line)
            reply = t.receive_line(5.0)
    finally:
        t.close()
    assert json.loads(reply) == expected


@needs_host
def test_cpp_core_out_of_memory_on_too_many_cars():
    cars = [{"id": f"E{i}", "floors": [0, 1], "v": 1.0, "a": 1.0, "t_open": 1.0, "t_close": 1.0,
             "t_board": 1.0, "cap": 4} for i in range(9)]
    t = ProcessTransport([str(HOST_BUILD)])
    t.open()
    try:
        t.send_line(encode({"type": "hello", "n": 0, "proto": 3, "method": "eta", "lobby": 0, "cars": cars}))
        assert json.loads(t.receive_line(5.0))["reason"] == "out_of_memory"
    finally:
        t.close()


@needs_host
@pytest.mark.slow
def test_cpp_core_parity_on_scenarios():
    """NFR-03 / ADR-5 on the PC: every decision of 2 seeds of each scenario, all methods."""
    ok, report = check_scenarios(str(B20_PATH.parent / "run.json"), ProcessTransport([str(HOST_BUILD)]),
                                 [1, 2], BOARD_METHODS)
    assert ok, report


@needs_host
@pytest.mark.parametrize("preset", ["clear_lobby", "smooth_ride", "classic"])
def test_cpp_core_parity_of_weighted_with_other_settings(preset):
    """Unequal weights and the direction rule (allow_detour off) through the C++ core."""
    ok, report = check_scenarios(str(B20_PATH.parent / "run.json"), ProcessTransport([str(HOST_BUILD)]),
                                 [3], ["weighted"], profiles=("mixed",), loads=(20.0,),
                                 settings=PRESETS[preset])
    assert ok, report
