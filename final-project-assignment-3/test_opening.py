"""Checks of opening.py. No result is computed here."""
import subprocess
import sys

import numpy as np
import pytest

import opening
from bench import T_END
from fast import LIBRARY
from grid import building, passengers
from opening import OnceSim
from ours import OurSim

CHECK = """
import opening
from bench import T_END
from fast import FastSim
from grid import building, passengers
opening.use_corrected()
for sc in {scenarios}:
    stream = passengers("check", *sc, 0)
    for price in (0.0, 0.15):
        a, b = (cls(building(*sc[:2]), stream, T_END, load_price=price).run().passenger_table()
                for cls in (opening.OnceSim, FastSim))
        assert (a["car"] == b["car"]).all() and (a["board"] == b["board"]).sum() > 100
print("same")
"""


def test_a_person_who_gets_out_is_planned_once():
    """A car opens on floor 4 with one person for floor 4 and one for floor 8."""
    for cls, stops in ((OurSim, [8, 4]), (OnceSim, [8])):
        sim = cls(building(10, 3), passengers("check", 10, 3, "lunch", 0.5, 0), T_END)
        car = sim.cars[0]
        car.floor, car.status, car.serve, car.dir, car.load = 4, opening.OPENING, 1, 1, 2
        car.door_t = sim.now = 2.0
        car.ndest[4] = car.ndest[8] = car.dsize[4] = car.dsize[8] = 1
        plan, _, _ = sim._plan(car)
        assert [floor for (_, floor), _ in sorted(plan.items(), key=lambda s: s[1])] == stops
        assert plan["c", 8] == pytest.approx(2 + 1.2 + 3 + 11.1)            # the stop on floor 4 takes as long
        assert (car.status, car.door_t, car.load, car.ndest[4], car.dsize[4]) == (opening.OPENING, 2.0, 2, 1, 1)


@pytest.mark.skipif(not opening.CORRECTED.exists(), reason="build it first: opening.build()")
def test_corrected_core_chooses_like_the_python_code():
    scenarios = [(10, 3, "uppeak", 1.3), (10, 4, "lunch", 0.5), (16, 3, "downpeak", 1.0)]
    done = subprocess.run([sys.executable, "-c", CHECK.format(scenarios=scenarios)], capture_output=True, text=True,
                          cwd=opening.ROOT)
    assert done.stdout.strip() == "same", done.stderr


@pytest.mark.skipif(not LIBRARY.exists(), reason="build core.dll first (see fast.py)")
def test_the_saved_file_has_every_run():
    rows = opening.load_rows()
    assert len({(r["floors"], r["cars"], r["pattern"], r["load"], r["rep"], r["price"]) for r in rows}) == 21600
    assert np.isfinite([r["RT900"] for r in rows]).all()
