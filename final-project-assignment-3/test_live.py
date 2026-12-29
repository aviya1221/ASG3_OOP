"""live.py: the clock and the shared board must not change a run. Uses the board's program, sped up."""
import json
import threading
import urllib.request

import pytest

import live
from board import METHODS, PROGRAM, Program, logged
from bench import T_END
from ours import OurSim

pytestmark = pytest.mark.skipif(not PROGRAM.exists(), reason="build board.exe first (see board.py)")


@pytest.fixture(scope="module")
def show():
    """A whole show at 40 times the speed, with a page that asks all the time."""
    states = []
    with Program() as link:
        s = live.Show(link, speed=40.0)
        server = live.serve(s, 0)
        url = "http://127.0.0.1:%d/" % server.server_address[1]
        result = []
        thread = threading.Thread(target=lambda: result.append(s.go()))
        thread.start()
        while thread.is_alive():
            states.append(json.load(urllib.request.urlopen(url + "state")))
            if states[-1]["phase"] == "ready":
                urllib.request.urlopen(url + "start", data=b"")
        states.append(json.load(urllib.request.urlopen(url + "state")))
        html = urllib.request.urlopen(url).read().decode()
        server.shutdown()
        server.server_close()
    return s, states, result, html


def test_the_whole_run_is_equal_to_the_pc(show):
    s, states, result, _ = show
    assert result == [True] and states[-1]["check"] == {"equal": 1028, "of": 1028}
    for sim, (_, price) in zip(s.sims, METHODS):
        assert sim.choices == logged(OurSim)(s.building, s.stream, T_END, load_price=price).run().choices


def test_the_page_never_sees_the_future(show):
    s, states, _, _ = show
    phases = [x["phase"] for x in states]
    assert phases.index("ready") < phases.index("live") and "error" not in phases
    seen = [x for x in states if x["phase"] == "live" and x["t"] < s.clock.high]
    assert len(seen) > 20 and all(a["t"] <= b["t"] for a, b in zip(seen, seen[1:]))
    for x in states:
        if x["phase"] == "ready":
            assert all(p[1] <= s.clock.low for run in x["runs"] for p in run["people"])


def test_two_shows_cannot_share_a_port(show):
    server = live.serve(show[0], 0)
    try:
        with pytest.raises(SystemExit, match="in use"):
            live.serve(show[0], server.server_address[1])
    finally:
        server.shutdown()
        server.server_close()


def test_the_page(show):
    s, _, _, html = show
    assert live.PLACE not in html and "src=" not in html
    data, _ = json.JSONDecoder().raw_decode(html[html.index("const D=") + 8:])
    assert data[0]["live"].startswith("a rehearsal") and data[0]["marked"] == [s.first, s.first + 1]
