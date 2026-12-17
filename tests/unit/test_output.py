"""OutputWriter, MetricsCollector, EventListener contract (TC-033, TC-034)."""
import json

import pytest

from app.elevator_sim.engine import Event, Passenger, RunResult
from app.elevator_sim.output import OUTPUT_HEADER, MetricsCollector, OutputWriter, natural_key
from app.elevator_sim.requests import Request
from tests.helpers import B2_PATH, load, oracle, read_rows, reqs, run_to_files


def test_natural_key_orders_ids_by_number():
    assert sorted(["R10", "R2", "R10.1", "R1"], key=natural_key) == ["R1", "R2", "R10", "R10.1"]


def test_tc033_output_file_format(tmp_path):
    b = load(B2_PATH)
    res, summary, csv_path, summary_path = run_to_files(
        b, reqs((1, 0.0, 0, 5), (2, 2.0, 7, 1), (3, 2.0, 3, 4)), tmp_path, "tc033")
    lines = csv_path.read_text().splitlines()
    assert lines[0] == ",".join(OUTPUT_HEADER) == "request_id,time_s,src,dst,elevator_id,event,floor"
    rows = read_rows(csv_path)
    assert len(rows) == 9
    for rid, src, dst in (("R1", "0", "5"), ("R2", "7", "1"), ("R3", "3", "4")):
        mine = [r for r in rows if r["request_id"] == rid]
        assert [r["event"] for r in mine] == ["ASSIGN", "PICKUP", "DROPOFF"]
        assert all((r["src"], r["dst"]) == (src, dst) for r in mine)
        assert (mine[1]["floor"], mine[2]["floor"]) == (src, dst)
    assert oracle(rows, b) == []
    assert json.loads(summary_path.read_text()) == summary


def test_tc034_waiting_time_metrics():
    ps = []
    for i, (call, arrive) in enumerate(((0, 30), (5, 45), (10, 60)), start=1):
        r = Request(f"R{i}", float(call), 0, 5)
        ps.append(Passenger(r, float(call), "E1", 1.0, 1.0, pickup_s=call + 10.0,
                            arrival_s=float(arrive)))
    mc = MetricsCollector()
    for p in ps:
        for kind, t in (("ASSIGN", p.original_call_s), ("PICKUP", p.pickup_s),
                        ("DROPOFF", p.arrival_s)):
            mc.on_event(Event(t, kind, p.request, "E1", 0))
    result = RunResult(ps, [p.request for p in ps], [], [], 60.0, False, [])
    s = mc.summary(result, "config/run.json", 42, "best_insertion")
    m = s["metrics"]
    assert (m["total_s"], m["mean_total_s"], m["max_total_s"]) == (120.0, 40.0, 50.0)
    assert (m["mean_wait_s"], m["mean_ride_s"]) == (10.0, 30.0)
    assert (s["seed"], s["allocator"], s["passengers"], s["retries"]) == (42, "best_insertion", 3, [])
    assert len(mc.events) == 9


def test_summary_lists_retry_links_and_counts_passengers_once():
    a = Request("R1", 0.0, 0, 5)
    b = Request("R1.1", 5.0, 0, 5, retry_of="R1")
    p = Passenger(b, 0.0, "E1", 1.0, 1.0, pickup_s=20.0, arrival_s=30.0)
    result = RunResult([Passenger(a, 0.0, "E1", 1, 1), p], [a, b], [("R1.1", "R1")], [], 30.0,
                       False, [])
    s = MetricsCollector().summary(result, "x", 1, "eta")
    assert s["requests"] == 2 and s["passengers"] == 1
    assert s["retries"] == [{"request_id": "R1.1", "retry_of": "R1"}]
    assert s["metrics"]["total_s"] == 30.0


def test_empty_run_summary():
    s = MetricsCollector().summary(RunResult([], [], [], [], 0.0, False, []), "x", 1, "eta")
    assert s["metrics"]["total_s"] == 0 and s["metrics"]["mean_total_s"] == 0.0


def test_writer_sorts_rows_by_time_kind_and_id(tmp_path):
    w = OutputWriter(tmp_path, "sorted")
    r10, r2 = Request("R10", 1.0, 0, 3), Request("R2", 1.0, 0, 4)
    for e in (Event(4.0, "PICKUP", r10, "E1", 0), Event(1.0, "ASSIGN", r10, "E1", 0),
              Event(1.0, "ASSIGN", r2, "E1", 0), Event(4.0, "PICKUP", r2, "E1", 0)):
        w.on_event(e)
    w.on_step(None)
    csv_path, _ = w.close({})
    assert [l.split(",")[0] + l.split(",")[5] for l in csv_path.read_text().splitlines()[1:]] == \
        ["R2ASSIGN", "R10ASSIGN", "R2PICKUP", "R10PICKUP"]
