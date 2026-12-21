"""RunController, gateway + engine + allocator + output in one process
(TC-004, TC-005, TC-014, TC-015, TC-025, TC-035). Board and 3D-view cases are listed
at the end as skipped, with the card that runs them."""
import json
from dataclasses import replace

import pytest

import app.elevator_sim.run as run_module
from app.elevator_sim.allocation import REGISTRY
from app.elevator_sim.config import ConfigError, GeneratorConfig
from app.elevator_sim.requests import RequestGenerator, boarding_draws
from app.elevator_sim.run import RunController, main
from tests.helpers import (B2_PATH, B20_PATH, REPO, AllocationGateway, LoadProbe, Recorder,
                           SimulationEngine, Spy, event_rows, load, oracle, read_rows, run_config)


def _write_run(tmp_path, method="best_insertion", n=3, esp32=False, name="run"):
    req = tmp_path / "requests.csv"
    rows = ["request_id,time_s,src,dst", "R1,0.0,0,5", "R2,2.0,7,1", "R3,4.0,3,4",
            "R4,6.0,9,0", "R5,8.0,2,6"][: n + 1]
    req.write_text("\n".join(rows) + "\n")
    data = {"schema_version": "1.0", "simulation_config": str(B2_PATH), "requests_file": str(req),
            "simulation": {"time_step_s": 0.1, "passenger_weight_kg": 75},
            "allocator": {"method": method},
            "esp32": {"enabled": esp32, "transport": "wifi", "timeout_ms": 1000, "max_retries": 3},
            "output_dir": str(tmp_path / "results")}
    p = tmp_path / f"{name}.json"
    p.write_text(json.dumps(data))
    return p


@pytest.mark.parametrize("method", ["nearest_car", "eta", "best_insertion"])
def test_tc004_method_from_run_file_reaches_summary(tmp_path, method, monkeypatch):
    asked = []
    real_get = REGISTRY.get
    monkeypatch.setattr(REGISTRY, "get", lambda name, *a: asked.append(name) or real_get(name, *a))
    result, summary, csv_path, summary_path = RunController().run(str(_write_run(tmp_path, method)))
    assert summary["allocator"] == method and asked == [method]
    assert json.loads(summary_path.read_text())["allocator"] == method


def test_tc004_unknown_method_rejected_before_the_run(tmp_path):
    with pytest.raises(ConfigError, match="method"):
        RunController().run(str(_write_run(tmp_path, "round_robin")))
    assert not (tmp_path / "results").exists()


def test_tc005_pc_only_mode_allocates_on_the_pc(tmp_path, monkeypatch):
    targets = []

    class Gw(AllocationGateway):
        def __init__(self, target, building):
            targets.append(target)
            super().__init__(target, building)

    monkeypatch.setattr(run_module, "AllocationGateway", Gw)
    result, summary, csv_path, _ = RunController().run(str(_write_run(tmp_path, n=5)))
    assert len(targets) == 1 and type(targets[0]).__name__ == "BestInsertionAllocator"
    assert sum(r["event"] == "ASSIGN" for r in read_rows(csv_path)) == 5
    assert not hasattr(run_module, "LinkClient")                 # no transport in PC-only mode


def test_hil_over_ble_refused(tmp_path):
    """S11 chose WiFi; a run file asking for BLE is refused before the run starts."""
    path = _write_run(tmp_path, esp32=True)
    data = json.loads(path.read_text())
    data["esp32"]["transport"] = "ble"
    path.write_text(json.dumps(data))
    with pytest.raises(ConfigError, match="BLE is not built"):
        RunController().run(str(path))


def test_cli_exit_codes(tmp_path, capsys):
    assert main([str(_write_run(tmp_path))]) == 0
    assert "W = " in capsys.readouterr().out
    assert main([str(_write_run(tmp_path, "round_robin", name="bad"))]) == 2


def test_generated_list_written_for_a_generator_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = json.loads((REPO / "config" / "run.json").read_text())
    data.update(simulation_config=str(B2_PATH), output_dir="out")
    data["generator"].update(end_s=120)
    p = tmp_path / "gen.json"
    p.write_text(json.dumps(data))
    result, summary, csv_path, _ = RunController().run(str(p))
    assert (tmp_path / "data" / "requests" / "gen.csv").exists() and summary["passengers"] > 0


def test_example_small_reproduces_the_committed_output(tmp_path, monkeypatch):
    """The worked example of doc 08 still gives the committed rows byte for byte."""
    monkeypatch.chdir(REPO)
    data = json.loads((REPO / "config" / "run-example-small.json").read_text())
    data["output_dir"] = str(tmp_path)
    p = tmp_path / "example-small.json"
    p.write_text(json.dumps(data))
    _, _, csv_path, _ = RunController().run(str(p))
    assert csv_path.read_bytes() == (REPO / "results" / "example-small.output.csv").read_bytes()


# --- evaluation scenarios on B20 (one seed per scenario, every method) --------------
SCENARIOS = ["up_peak", "mixed", "down_peak", "inter_floor"]


def _scenario(profile, seed=1, rate=10.0, end_s=3600.0):
    b = replace(load(B20_PATH), seed=seed)
    gen = GeneratorConfig(0.0, end_s, profile, rate, 0.85)
    return b, RequestGenerator(b, gen).requests()


def _engine(b, requests, allocator):
    eng = SimulationEngine(b, run_config(B20_PATH), AllocationGateway(allocator, b),
                           boarding_draws(requests, b.seed))
    rec, probe = Recorder(), LoadProbe(eng)
    eng.add_listener(rec)
    eng.add_listener(probe)
    return eng, rec, probe


@pytest.mark.slow
@pytest.mark.parametrize("profile", SCENARIOS)
@pytest.mark.parametrize("method", ["nearest_car", "eta", "best_insertion"])
def test_tc014_tc025_every_request_delivered_once_capacity_kept(profile, method):
    b, requests = _scenario(profile)
    eng, rec, probe = _engine(b, requests, REGISTRY.get(method, b, 75))
    res = eng.run(requests)
    assert not res.stopped_early
    assert oracle(event_rows(rec.events), b, dict(res.retries)) == []
    delivered = {p.request.request_id for p in res.passengers if p.arrival_s is not None}
    roots = {r.request_id for r in requests}
    chains = dict(res.retries)
    def root(rid):
        while rid in chains:
            rid = chains[rid]
        return rid
    assert {root(r) for r in delivered} == roots and len(delivered) == len(roots)
    assert probe.violations == []


@pytest.mark.slow
def test_tc015_one_call_per_request_and_allocation_kept():
    b, requests = _scenario("up_peak", rate=20.0)
    spy = Spy(REGISTRY.get("best_insertion", b, 75))
    eng, rec, _ = _engine(b, requests, spy)
    res = eng.run(requests)
    ids = [r.request_id for _, r, _ in spy.calls]
    assert len(ids) == len(set(ids)) == len(res.requests)
    rows = event_rows(rec.events)
    for rid in ids:
        assert len({r["elevator_id"] for r in rows if r["request_id"] == rid}) == 1


@pytest.mark.slow
def test_tc035_output_reproducible(tmp_path):
    from tests.helpers import run_to_files
    b, requests = _scenario("mixed")
    first = None
    for i in range(10):
        _, _, csv_path, summary_path = run_to_files(b, requests, tmp_path / str(i), "tc035")
        files = (csv_path.read_bytes(), summary_path.read_bytes())
        first = first or files
        assert files == first


# --- cases that need the board (S11b) or a person at the 3D view (S12) ------------
# Link cases without the board: tests/integration/test_link.py.
@pytest.mark.skip(reason="needs the flashed ESP32: python -m app.elevator_sim.parity "
                         "config/run-hil.json; passed on the board in S11b, "
                         "results/evaluation/esp32-hil-run.md")
@pytest.mark.parametrize("tc", ["TC-040", "TC-044 on the board", "TC-045"])
def test_board_cases(tc):
    pass


@pytest.mark.skip(reason="demonstration with the 3D window (S12); scripted check done in S8c")
@pytest.mark.parametrize("tc", ["TC-037", "TC-038"])
def test_view_cases(tc):
    pass
