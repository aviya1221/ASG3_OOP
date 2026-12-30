"""ESP32 link: the PC side (EDD-Link, SDD §2.6) and a PC copy of the firmware's
message handler (EDD-Firmware, SDD §2.9).

Protocol (doc 06, "PC <-> ESP32 message protocol"): UTF-8 JSON, one object per
line ending in "\\n", at most 4,096 bytes; types hello / ready / alloc / result /
error; every message has "type" and "n". The ESP32 is stateless apart from the
`hello` parameters, so a resent `alloc` gets the same answer.

* `LinkClient` is an `Allocator`: the Allocation Gateway calls it in HIL mode.
* `Transport` hides how lines travel: `WifiTransport` (TCP socket, S11 decision),
  `LoopbackTransport` (PC copy of the firmware, no board) and `ProcessTransport`
  (the firmware's C++ core built for the PC, stdin/stdout; parity checks).
* `AllocationService` is the PC copy of the firmware's `handle_line`.
"""
from __future__ import annotations

import json
import logging
import select
import socket
import statistics
import subprocess
import threading
import time
from collections import deque

from .allocation import BOARD_METHODS, REGISTRY, AllocationError, Allocator, LinkError
from .config import Building, ElevatorSpec, LinkConfig, WeightedConfig
from .requests import Request
from .route import PlanStop
from .state import BuildingState, ElevatorState

log = logging.getLogger("elevator_sim.link")

PROTO = 3
MAX_LINE = 4096                  # bytes per line, "\n" included (ESP32 line buffer)
FW_VERSION = "0.2.0"             # same as FW_VERSION in firmware/lib/alloc/service.h
DEFAULT_WIFI_ADDRESS = "192.168.4.1:3333"   # the board's own access point (firmware/README.md)


def encode(msg: dict) -> str:
    """One protocol line (without the "\\n"); compact, floats as Python's repr."""
    return json.dumps(msg, separators=(",", ":"), allow_nan=False)


# --- transports ------------------------------------------------------------------
class Transport:
    """Carries text lines. `receive_line` returns None on timeout and raises
    ConnectionError when the link is lost."""

    def open(self) -> None:
        pass

    def send_line(self, line: str) -> None:
        raise NotImplementedError

    def receive_line(self, timeout_s: float) -> str | None:
        raise NotImplementedError

    def close(self) -> None:
        pass


class LoopbackTransport(Transport):
    """Hands each line to a PC copy of `AllocationService` (rollout step 3, no board)."""

    def __init__(self, service: "AllocationService | None" = None):
        self.service = service or AllocationService()
        self._replies: deque[str] = deque()

    def send_line(self, line: str) -> None:
        reply = self.service.handle_line(line)
        if reply is not None:
            self._replies.append(reply)

    def receive_line(self, timeout_s: float) -> str | None:
        return self._replies.popleft() if self._replies else None


class _StreamLines:
    """Splits a byte stream into lines."""

    def __init__(self):
        self.buf = b""

    def pop(self) -> str | None:
        i = self.buf.find(b"\n")
        if i < 0:
            return None
        line, self.buf = self.buf[:i], self.buf[i + 1:]
        return line.decode("utf-8", errors="replace").rstrip("\r")


class WifiTransport(Transport):
    """One TCP connection to the board (default: its own access point)."""

    def __init__(self, address: str = DEFAULT_WIFI_ADDRESS, connect_timeout_s: float = 5.0):
        host, _, port = address.rpartition(":")
        if not host or not port.isdigit():
            raise ValueError(f"esp32.address: expected host:port, got {address!r}")
        self.host, self.port = host, int(port)
        self.connect_timeout_s = connect_timeout_s
        self.sock: socket.socket | None = None
        self._lines = _StreamLines()

    def open(self) -> None:
        try:
            self.sock = socket.create_connection((self.host, self.port), self.connect_timeout_s)
        except OSError as exc:
            raise ConnectionError(f"cannot connect to {self.host}:{self.port}: {exc}") from exc
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._lines = _StreamLines()

    def send_line(self, line: str) -> None:
        if self.sock is None:
            raise ConnectionError("not connected")
        try:
            self.sock.sendall(line.encode("utf-8") + b"\n")
        except OSError as exc:
            raise ConnectionError(str(exc)) from exc

    def receive_line(self, timeout_s: float) -> str | None:
        if self.sock is None:
            raise ConnectionError("not connected")
        deadline = time.monotonic() + timeout_s
        while (line := self._lines.pop()) is None:
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            ready, _, _ = select.select([self.sock], [], [], left)
            if not ready:
                return None
            try:
                chunk = self.sock.recv(4096)
            except OSError as exc:
                raise ConnectionError(str(exc)) from exc
            if not chunk:
                raise ConnectionError("connection closed by the board")
            self._lines.buf += chunk
        return line

    def close(self) -> None:
        if self.sock is not None:
            try:
                self.sock.close()
            finally:
                self.sock = None


class ProcessTransport(Transport):
    """Runs a program that speaks the protocol on stdin/stdout, e.g. the firmware's
    C++ core built for the PC (firmware/host/). Used by the parity check."""

    def __init__(self, command: list[str]):
        self.command = command
        self.proc: subprocess.Popen | None = None
        self._queue: deque[str] = deque()
        self._cv = threading.Condition()
        self._eof = False

    def open(self) -> None:
        self.proc = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     bufsize=0)
        self._eof = False
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self) -> None:
        lines = _StreamLines()
        for chunk in iter(lambda: self.proc.stdout.read(65536), b""):   # raw pipe: partial reads
            lines.buf += chunk
            while (line := lines.pop()) is not None:
                with self._cv:
                    self._queue.append(line)
                    self._cv.notify()
        with self._cv:
            self._eof = True
            self._cv.notify()

    def send_line(self, line: str) -> None:
        try:
            self.proc.stdin.write(line.encode("utf-8") + b"\n")
            self.proc.stdin.flush()
        except OSError as exc:
            raise ConnectionError(str(exc)) from exc

    def receive_line(self, timeout_s: float) -> str | None:
        with self._cv:
            self._cv.wait_for(lambda: self._queue or self._eof, timeout_s)
            if self._queue:
                return self._queue.popleft()
            if self._eof:
                raise ConnectionError("process ended")
            return None

    def close(self) -> None:
        if self.proc is not None:
            self.proc.stdin.close()
            self.proc.wait(timeout=5)
            self.proc = None


def make_transport(link: LinkConfig) -> Transport:
    if link.transport == "wifi":
        return WifiTransport(link.address or DEFAULT_WIFI_ADDRESS)
    if link.transport == "loopback":
        return LoopbackTransport()
    raise ValueError(f"esp32.transport: {link.transport!r} is not built (S11 chose WiFi)")


# --- PC side ---------------------------------------------------------------------
def hello_cars(building: Building, passenger_weight_kg: float) -> list[dict]:
    return [{"id": e.id, "floors": sorted(e.served_floors), "v": e.max_speed, "a": e.acceleration,
             "t_open": e.door_open_s, "t_close": e.door_close_s, "t_board": e.boarding_mean_s,
             "cap": e.capacity_persons(passenger_weight_kg)} for e in building.elevators]


def hello_weighted(settings: WeightedConfig) -> dict:
    """Settings of `weighted`. mu is not here: the board computes it from each state."""
    return {"floor_weight": settings.floor_weight, "cabin_weight": settings.cabin_weight,
            "allow_detour": settings.allow_detour, "load_price": settings.load_price}


class LinkClient(Allocator):
    """Sends each request with the elevator state to the ESP32 and returns its answer.

    Timeout -> resend the same line (same `n`), at most `max_retries` resends, then
    `LinkError` (REQ-64..66). A `result` naming an unknown car, or an `error`, is a
    failed try (REQ-67); a reply with another `n` is dropped. A lost connection is
    reopened once (new `hello`), then the same line is resent (TC-044).
    """

    def __init__(self, transport: Transport, building: Building, passenger_weight_kg: float,
                 timeout_ms: int, max_retries: int, settings: WeightedConfig | None = None):
        self.transport = transport
        self.settings = settings or WeightedConfig()    # sent only for the method `weighted`
        self.building = building
        self.weight = passenger_weight_kg
        self.timeout_s = timeout_ms / 1000.0
        self.max_retries = max_retries
        self.method = ""
        self.n = 0
        self.car_ids = {e.id for e in building.elevators}
        self.round_trips_ms: list[float] = []
        self.timeouts = 0
        self.resends = 0
        self.rejected = 0
        self.reconnects = 0
        self.firmware = ""

    def name(self) -> str:
        return self.method

    # hello / ready
    def open(self, method: str) -> None:
        self.method = method
        try:
            self.transport.open()
        except ConnectionError as exc:
            raise LinkError(f"link: {exc}") from exc
        self._hello()

    def _hello(self) -> None:
        msg = {"type": "hello", "n": 0, "proto": PROTO, "method": self.method,
               "lobby": self.building.lobby, "cars": hello_cars(self.building, self.weight)}
        if self.method == "weighted":
            msg["weighted"] = hello_weighted(self.settings)
        line = encode(msg)
        reply = self._exchange(line, 0, "hello")
        if reply.get("type") != "ready" or reply.get("method") != self.method:
            raise LinkError(f"link: hello answered with {reply!r}, expected ready for {self.method}")
        self.firmware = str(reply.get("fw", ""))
        log.info("ESP32 ready: firmware %s, method %s", self.firmware, self.method)

    def close(self) -> None:
        self.transport.close()

    # alloc / result
    def allocate(self, request: Request, state: BuildingState) -> str:
        self.n += 1
        line = encode({"type": "alloc", "n": self.n,
                       "req": {"id": request.request_id, "t": request.time_s,
                               "src": request.src, "dst": request.dst},
                       "cars": state.to_message()})
        if len(line.encode("utf-8")) + 1 > MAX_LINE:
            raise LinkError(f"request {request.request_id}: alloc message longer than {MAX_LINE} bytes")
        reply = self._exchange(line, self.n, request.request_id, check_result=True)
        return reply["elevator_id"]

    def _exchange(self, line: str, n: int, what: str, check_result: bool = False) -> dict:
        tries, reconnected = 0, False
        while True:
            start = time.perf_counter()
            try:
                self.transport.send_line(line)
                reply = self._wait(n)
            except ConnectionError as exc:
                if reconnected:
                    raise LinkError(f"link lost again at {what}: {exc}") from exc
                reconnected = True
                self._reconnect(what, exc)
                continue
            if reply is None:
                self.timeouts += 1
                log.warning("link timeout: %s (n = %d), try %d", what, n, tries + 1)
            elif reply.get("type") == "error":
                self.rejected += 1
                log.error("link: ESP32 error %r for %s (n = %d)", reply.get("reason"), what, n)
            elif check_result and (reply.get("type") != "result"
                                   or reply.get("elevator_id") not in self.car_ids):
                self.rejected += 1
                log.error("link: rejected reply for %s: %r (unknown elevator ID)", what, reply)
            else:
                if check_result:
                    self.round_trips_ms.append((time.perf_counter() - start) * 1000.0)
                return reply
            tries += 1
            if tries > self.max_retries:
                raise LinkError(f"link: no valid reply for {what} after {tries} tries")
            self.resends += 1

    def _reconnect(self, what: str, exc: Exception) -> None:
        self.reconnects += 1
        log.warning("link lost at %s (%s): reconnecting once", what, exc)
        self.transport.close()
        try:
            self.transport.open()
        except ConnectionError as exc2:
            raise LinkError(f"link lost at {what} and reconnect failed: {exc2}") from exc2
        self._hello()

    def _wait(self, n: int) -> dict | None:
        deadline = time.monotonic() + self.timeout_s
        while True:
            left = deadline - time.monotonic()
            line = self.transport.receive_line(max(left, 0.0))
            if line is None:
                return None
            try:
                msg = json.loads(line)
            except ValueError:
                log.warning("link: unreadable line dropped: %.80s", line)
                continue
            if isinstance(msg, dict) and msg.get("n") == n:
                return msg
            log.info("link: reply with n = %r dropped (waiting for %d)",
                     msg.get("n") if isinstance(msg, dict) else None, n)

    def stats(self) -> dict:
        rt = self.round_trips_ms
        return {"firmware": self.firmware, "requests": len(rt), "timeouts": self.timeouts,
                "resends": self.resends, "rejected": self.rejected, "reconnects": self.reconnects,
                "round_trip_ms_median": round(statistics.median(rt), 2) if rt else None,
                "round_trip_ms_max": round(max(rt), 2) if rt else None}


# --- PC copy of the firmware -------------------------------------------------------
class AllocationService:
    """`handle_line(line) -> line`, the same contract as the firmware (EDD-Firmware).
    Keeps only the `hello` parameters between messages."""

    def __init__(self):
        self.allocator: Allocator | None = None
        self.method = ""
        self.received: list[str] = []          # every line handled (tests)
        self.answers: list[str] = []

    @staticmethod
    def _error(n, reason: str) -> str:
        return encode({"type": "error", "n": n if isinstance(n, int) else -1, "reason": reason})

    def handle_line(self, line: str | bytes) -> str:
        raw = line.encode("utf-8") if isinstance(line, str) else line
        self.received.append(raw.decode("utf-8", errors="replace"))
        if len(raw.rstrip(b"\n")) + 1 > MAX_LINE:
            answer = self._error(-1, "too_long")
        else:
            answer = self._handle(raw)
        self.answers.append(answer)
        return answer

    def _handle(self, raw: bytes) -> str:
        try:
            msg = json.loads(raw)
        except ValueError:
            return self._error(-1, "bad_message")
        if not isinstance(msg, dict):
            return self._error(-1, "bad_message")
        n = msg.get("n")
        if not isinstance(n, int) or isinstance(n, bool) or n < 0:
            return self._error(-1, "bad_message")
        try:
            if msg.get("type") == "hello":
                return self._hello(msg, n)
            if msg.get("type") == "alloc":
                return self._alloc(msg, n)
        except (KeyError, IndexError, TypeError, ValueError, AllocationError):
            return self._error(n, "bad_message")
        return self._error(n, "bad_message")

    def _hello(self, msg: dict, n: int) -> str:
        if msg["proto"] != PROTO:
            return self._error(n, "bad_message")
        method = msg["method"]
        if method not in BOARD_METHODS:         # the same list as the firmware
            self.allocator = None
            return self._error(n, "unknown_method")
        # cap arrives in persons; passenger weight 1 makes capacity_persons() return it
        specs = tuple(ElevatorSpec(
            id=str(c["id"]), served_floors=frozenset(int(f) for f in c["floors"]),
            initial_floor=int(c["floors"][0]), max_speed=float(c["v"]),
            acceleration=float(c["a"]), door_open_s=float(c["t_open"]),
            door_close_s=float(c["t_close"]), max_persons=int(c["cap"]),
            max_weight_kg=float(int(c["cap"])), boarding_mean_s=float(c["t_board"]),
            boarding_std_s=0.0, boarding_min_s=0.0) for c in msg["cars"])
        if any(not (s.max_speed > 0 and s.acceleration > 0) for s in specs):
            raise ValueError("speed and acceleration must be > 0")
        floors = tuple(sorted({f for s in specs for f in s.served_floors}))
        building = Building("esp32", floors, int(msg["lobby"]), 0, specs)
        settings = self._weighted(msg["weighted"]) if method == "weighted" else None
        self.allocator = REGISTRY.get(method, building, 1.0, settings)
        self.method = method
        return encode({"type": "ready", "n": n, "fw": FW_VERSION, "method": method})

    @staticmethod
    def _weighted(w: dict) -> WeightedConfig:
        s = WeightedConfig(float(w["floor_weight"]), float(w["cabin_weight"]), w["allow_detour"],
                           float(w["load_price"]))
        if not (s.floor_weight > 0 and s.cabin_weight > 0 and s.load_price >= 0
                and isinstance(s.allow_detour, bool)):
            raise ValueError("bad settings of weighted")
        return s

    def _alloc(self, msg: dict, n: int) -> str:
        if self.allocator is None:
            return self._error(n, "no_hello")
        q = msg["req"]
        request = Request(str(q["id"]), float(q["t"]), int(q["src"]), int(q["dst"]))
        cars = tuple(ElevatorState(str(c["id"]), float(c["pos"]), int(c["next"]), int(c["dir"]),
                                   int(c["load"]),
                                   tuple(PlanStop(int(s[0]), int(s[1]), int(s[2]), int(s[3]))
                                         for s in c["stops"]))
                     for c in msg["cars"])
        e = self.allocator.allocate(request, BuildingState(request.time_s, cars))
        return encode({"type": "result", "n": n, "elevator_id": e})
