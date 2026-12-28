"""core.cpp must make every choice exactly as the Python code does. Pilot passengers only."""
import numpy as np
import pytest

from bench import BUILDINGS, Sim
from fast import LIBRARY, FastSim
from ours import OurSim
from test_ours import CASES, T_END, passengers

pytestmark = pytest.mark.skipif(not LIBRARY.exists(), reason="build core.dll first (see fast.py)")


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


def assert_same(a, b):
    assert a.choices == b.choices and len(a.choices) > 0
    np.testing.assert_array_equal(a.board_t, b.board_t)          # bit for bit
    np.testing.assert_array_equal(a.alight_t, b.alight_t)


@pytest.mark.parametrize("b,pattern,load", CASES)
@pytest.mark.parametrize("load_price", (0.1, 1.0))
def test_same_choices_as_our_rule(b, pattern, load, load_price):
    a = passengers(b, pattern, load)
    assert_same(logged(OurSim)(BUILDINGS[b], a, T_END, load_price=load_price).run(),
                logged(FastSim)(BUILDINGS[b], a, T_END, load_price=load_price).run())


@pytest.mark.parametrize("b,pattern,load", CASES)
def test_price_zero_is_dcs_of_the_paper(b, pattern, load):
    a = passengers(b, pattern, load)
    assert_same(logged(Sim)(BUILDINGS[b], "DCS", a, T_END).run(),
                logged(FastSim)(BUILDINGS[b], a, T_END, load_price=0.0).run())


def test_refuses_passengers_with_priority():
    with pytest.raises(ValueError):
        FastSim(BUILDINGS[0], passengers(0, "lunch", 0.5), T_END, priority_share=0.15)
