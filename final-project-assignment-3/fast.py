"""OurSim with the choice of the car made by core.cpp: the same results, many times faster.

Only the calculation inside `_alloc_dcs` moves to C++. The simulator itself, its cars, doors
and passengers stay liftsim's Python code. test_fast.py compares every choice.

Build once, with any C++17 compiler (`pip install ziglang` brings one):
    python -m ziglang c++ -std=c++17 -O2 -ffp-contract=off -mcpu=baseline -shared -o build/core.dll core.cpp
"""
import ctypes
from array import array
from pathlib import Path

from ours import OurSim

LIBRARY = Path(__file__).resolve().parent / "build" / "core.dll"
OPENING = 2


def _load():
    lib = ctypes.CDLL(str(LIBRARY))
    i, d, p = ctypes.c_int, ctypes.c_double, ctypes.c_void_p
    lib.core_new.argtypes, lib.core_new.restype = [i, i, i, d, d, d, p, p], p
    lib.core_free.argtypes, lib.core_free.restype = [p], None
    lib.core_car.argtypes, lib.core_car.restype = [p, i, p, d, d], i
    lib.core_choose.argtypes, lib.core_choose.restype = [p, d, i, i, i, d], i
    return lib


class FastSim(OurSim):
    lib = None

    def __init__(self, building, arrivals, t_end, load_price=0.1, **options):
        super().__init__(building, arrivals, t_end, load_price, **options)
        if any(self.pri):
            raise ValueError("core.cpp is written for passengers who are all equal")
        if FastSim.lib is None:
            FastSim.lib = _load()
        b, tf, ds = self.b, array("d", self.tf), array("d", self.ds)
        self._core = self.lib.core_new(self.nlev, len(self.cars), self.cap, b.t_open, b.t_close,
                                       b.t_p, tf.buffer_info()[0], ds.buffer_info()[0])
        if not self._core:
            raise ValueError("the building is too large for core.cpp")

    def __del__(self):
        if getattr(self, "_core", None):
            self.lib.core_free(self._core)

    def _send(self, c):
        """Give the present state of one car to core.cpp."""
        queue = len(self.queue[c.floor][0 if c.serve == 1 else 1]) if c.status == OPENING and c.serve else 0
        pickups = [(stop, people) for stop, people in c.pick.items() if people]
        v = [c.status, c.floor, c.dir, c.serve, c.s, c.target, c.load, queue, len(pickups), *c.ndest]
        target = self.ad
        for (floor, direction), people in pickups:
            v += (floor, direction, len(people))
            v += [target[p] for p in people]
        v = array("i", v)
        if self.lib.core_car(self._core, c.i, v.buffer_info()[0], c.t0, c.door_t):
            raise ValueError("the car has too many stops for core.cpp")

    def _choose(self, i, exclude):
        return self.cars[self.lib.core_choose(self._core, self.now, self.ao[i], self.ad[i],
                                              exclude, self.load_price)]

    def _alloc_dcs(self, i, exclude=-1):
        for c in self.cars:
            self._send(c)
        return self._choose(i, exclude), None

    def _reallocate_dcs(self, ids, exclude):
        """Passengers left behind by a full car. They all choose again at the same moment, and
        each choice changes only the chosen car, so only that car is sent again."""
        for c in self.cars:
            self._send(c)
        for i in ids:
            c = self._choose(i, exclude)
            self._give_pickup(i, c)
            self._send(c)
