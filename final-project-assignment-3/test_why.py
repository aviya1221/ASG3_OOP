"""Checks of the measurements in why.py. No result is computed here."""
import numpy as np
import pytest

import why
from bench import T_END
from fast import LIBRARY, FastSim
from grid import GRID, building, passengers
from ours import OurSim

pytestmark = pytest.mark.skipif(not LIBRARY.exists(), reason="build core.dll first (see fast.py)")
SCENARIOS = [(10, 4, "uppeak", 1.3), (16, 4, "uppeak", 0.7), (10, 3, "lunch", 1.15), (10, 4, "downpeak", 1.3)]


def make(sim, scenario, **settings):
    return sim(building(*scenario[:2]), passengers("verify", *scenario, 0), T_END, **settings)


def with_rule(scenario, name):
    sim = make(why.RuleSim, scenario)
    sim.rule = (why.RULES | why.CONSTANTS)[name]
    return sim.run()


def same(a, b):
    return a.pcar == b.pcar and np.array_equal(a.alight_t, b.alight_t, equal_nan=True)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_without_a_change_it_is_the_original_method(scenario):
    for name, price in (("DCS", 0.0), ("ours", why.PRICE)):
        assert same(with_rule(scenario, name), make(FastSim, scenario, load_price=price).run())


@pytest.mark.parametrize("name", ["limited", "mu 4"])
def test_the_rule_equals_the_python_code(name):
    """The same rule, written directly into the Python method."""
    rule = (why.RULES | why.CONSTANTS)[name]

    class Direct(OurSim):
        def _mu(self):
            people = why.people_per_car(self)
            return rule(people, self.cap) if people else 0.0

    assert same(with_rule(SCENARIOS[0], name), make(Direct, SCENARIOS[0]).run())


def test_the_limit_is_reached_only_in_heavy_traffic():
    assert max(with_rule(SCENARIOS[0], "limited").mu_log) == pytest.approx(why.PRICE * 5)
    assert max(with_rule(SCENARIOS[0], "ours").mu_log) > why.PRICE * 10
    assert same(with_rule((16, 6, "uppeak", 0.5), "limited"), with_rule((16, 6, "uppeak", 0.5), "ours"))


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("price", [0.0, why.PRICE])
def test_writing_down_both_choices_changes_nothing(scenario, price):
    both = make(why.BothSim, scenario, load_price=price).run()
    assert same(both, make(FastSim, scenario, load_price=price).run())
    differ = [p for p in both.pairs if p]
    assert 0 < len(differ) < len(both.pairs)
    # in the same situation, each method prefers its own car
    assert all(dcs["DCS"] <= ours["DCS"] and ours["longer"] < dcs["longer"] for dcs, ours in differ)


def test_the_design():
    assert len(why.CHOICE_GRID) == 180 and len(why.OVERLOAD) == 20
    assert set(why.CHOICE_GRID) <= set(GRID)
