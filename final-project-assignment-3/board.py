"""The choice of the car made by the ESP32's code, for DCS (load price 0) and for our method.

The simulator runs on the PC. For every choice it sends the state of all cars as one JSON line
and gets back the number of a car (format: firmware/lib/choose/service.h). Simulated time
stands still while it waits, so the results do not depend on the speed of the board.

`Program` runs the board's code as a program on the PC, for checks without a board:
    python board.py                 compare its choices with the PC in all 20 buildings
The PC side there is core.dll, for speed; `grid.py verify` compares core.dll with the Python code,
and test_board.py compares the board's code with the Python code directly.

Build it first (the compiler comes with `pip install ziglang==0.17.1`):
    python -m ziglang c++ -std=c++17 -O2 -ffp-contract=off -mcpu=baseline -o build/board.exe
           firmware/host/host.cpp firmware/lib/choose/service.cpp firmware/lib/choose/json_reader.cpp
"""
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ours import OurSim

PROGRAM = Path(__file__).resolve().parent / "build" / "board.exe"
OPENING = 2
MAX_LINE = 4096


class BoardError(RuntimeError):
    pass


class Program:
    """The board's code as a program on the PC."""
    def __init__(self):
        self.process = subprocess.Popen([str(PROGRAM)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def ask(self, line):
        self.process.stdin.write(line)
        self.process.stdin.flush()
        return self.process.stdout.readline()

    def close(self):
        self.process.stdin.close()
        self.process.wait()
        self.process.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def car_state(sim, c):
    """The numbers of one car, as service.h describes them."""
    queue = len(sim.queue[c.floor][0 if c.serve == 1 else 1]) if c.status == OPENING and c.serve else 0
    pickups = [(stop, people) for stop, people in c.pick.items() if people]
    riders = [(f, n) for f, n in enumerate(c.ndest) if n]
    v = [c.t0, c.door_t, c.status, c.floor, c.dir, c.serve, c.s, c.target, c.load, queue, len(pickups),
         len(riders)]
    for pair in riders:
        v += pair
    for (floor, direction), people in pickups:
        groups = {}                                  # in the order in which the floors first appear
        for p in people:
            groups[sim.ad[p]] = groups.get(sim.ad[p], 0) + 1
        v += (floor, direction, len(people), len(groups))
        for pair in groups.items():
            v += pair
    return v


class BoardSim(OurSim):
    """OurSim, but `link` chooses the car. link.ask(line) returns the reply line."""
    def __init__(self, building, arrivals, t_end, link, load_price=0.15, **options):
        super().__init__(building, arrivals, t_end, load_price, **options)
        if any(self.pri):
            raise ValueError("the board's code is written for passengers who are all equal")
        self.link, self.n, self.longest = link, 0, 0
        b = self.b
        self._ask("ready", type="hello", proto=1, nlev=self.nlev, cars=len(self.cars), cap=self.cap,
                  t_open=b.t_open, t_close=b.t_close, t_p=b.t_p, price=load_price,
                  tf=[float(x) for x in self.tf], ds=[float(x) for x in self.ds])

    def _ask(self, expected, type, **fields):
        self.n += 1
        # "type" and "n" come first: the board needs the type to read the rest
        line = json.dumps({"type": type, "n": self.n, **fields}, separators=(",", ":"), allow_nan=False)
        line = line.encode() + b"\n"
        self.longest = max(self.longest, len(line))
        if len(line) > MAX_LINE:
            raise BoardError(f"the message has {len(line)} bytes, the board reads {MAX_LINE}")
        text = self.link.ask(line)
        try:
            reply = json.loads(text)
        except ValueError:
            raise BoardError(f"no valid reply: {text!r}") from None
        if reply.get("type") != expected or reply.get("n") != self.n:
            raise BoardError(f"expected {expected} {self.n}, got {reply}")
        return reply

    def _alloc_dcs(self, i, exclude=-1):
        reply = self._ask("result", type="choose", now=float(self.now), src=self.ao[i], dst=self.ad[i],
                          **{"not": exclude}, cars=[car_state(self, c) for c in self.cars])
        return self.cars[reply["car"]], None


def logged(simulator):
    """The same simulator, with a list of all choices, also of passengers who choose again."""
    class Logged(simulator):
        def run(self):
            self.choices = []
            return super().run()

        def _give_pickup(self, i, c):
            self.choices.append((i, c.i))
            super()._give_pickup(i, c)
    return Logged


def compare(job):
    """One run on the PC and one with the board's program. Returns choices, differences, longest line."""
    from fast import FastSim
    from grid import T_END, building, passengers
    scenario, rep, price = job
    b, stream = building(*scenario[:2]), passengers("verify", *scenario, rep)
    pc = logged(FastSim)(b, stream, T_END, load_price=price).run()
    with Program() as link:
        board = logged(BoardSim)(b, stream, T_END, link, load_price=price).run()
    different = sum(x != y for x, y in zip(pc.choices, board.choices))
    different += abs(len(pc.choices) - len(board.choices))
    return job, len(pc.choices), different, board.longest


def main():
    from grid import CARS, HEIGHTS, LOADS, TRAFFIC, WORKERS
    # every building with every traffic pattern; the loads take turns, both methods in each
    jobs = [((f, c, p, LOADS[(i + i // 6) % len(LOADS)]), 0, price)
            for i, (f, c, p) in enumerate((f, c, p) for f in HEIGHTS for c in CARS for p in TRAFFIC)
            for price in (0.0, 0.15)]
    jobs.sort(key=lambda j: -j[0][0] * j[0][1] * j[0][3])          # the long ones first
    total = {0.0: [0, 0, 0], 0.15: [0, 0, 0]}
    longest = 0
    with ProcessPoolExecutor(WORKERS) as pool:
        for job, choices, different, line in pool.map(compare, jobs):
            t = total[job[2]]
            t[0] += 1
            t[1] += choices
            t[2] += different
            longest = max(longest, line)
            if different:
                print("DIFFERENT:", job, different, flush=True)
    for price, name in ((0.0, "DCS"), (0.15, "ours")):
        runs, choices, different = total[price]
        print(f"{name}: {runs} runs, {choices:,} choices, {different} different from the PC")
    print(f"longest message: {longest} of {MAX_LINE} bytes")


if __name__ == "__main__":
    main()
