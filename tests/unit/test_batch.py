"""Evaluation batch: paired runs and the comparison table (RunController.run_batch)."""
import json

from app.elevator_sim.batch import _seeds, comparison_table, main
from app.elevator_sim.run import RunController
from tests.helpers import REPO


def _short_run_file(tmp_path):
    data = json.loads((REPO / "config" / "run.json").read_text())
    data["simulation_config"] = str(REPO / "config" / "simulation.json")
    data["generator"]["end_s"] = 120
    p = tmp_path / "short.json"
    p.write_text(json.dumps(data))
    return p


def test_run_batch_is_paired_and_table_lists_every_method(tmp_path):
    runs = RunController().run_batch(str(_short_run_file(tmp_path)), profiles=["up_peak"],
                                     loads=[10.0], seeds=range(1, 3))
    assert len(runs) == 2 * 4
    for seed in (1, 2):
        same = [r for r in runs if r["seed"] == seed]
        assert len({r["passengers"] for r in same}) == 1
    table = comparison_table(runs, ["nearest_car", "eta", "best_insertion", "weighted"])
    assert "| up_peak | 10 |" in table and "+0.0 %" in table and "/2 |" in table
    assert all(k in runs[0]["metrics"] for k in ("stops", "floors_travelled", "retries"))


def test_batch_cli_writes_runs_and_table(tmp_path):
    out = tmp_path / "eval"
    assert main([str(_short_run_file(tmp_path)), "--seeds", "1", "--profiles", "mixed",
                 "--loads", "10", "--out", str(out)]) == 0
    assert len(json.loads((out / "runs.json").read_text())["runs"]) == 4
    assert (out / "comparison.md").read_text().startswith("# Evaluation")


def test_seed_ranges():
    assert list(_seeds("1-3")) == [1, 2, 3] and list(_seeds("4")) == [4]
