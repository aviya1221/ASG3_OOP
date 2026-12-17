"""Request, CsvRequestReader, RequestGenerator (TC-007..TC-009, TC-011, TC-028..TC-032)."""
from collections import Counter
from dataclasses import replace

import pytest

from app.elevator_sim.config import GeneratorConfig
from app.elevator_sim.requests import (REQUEST_HEADER, CsvRequestReader, Request,
                                       RequestGenerator, boarding_draws, sort_requests)
from tests.helpers import B1_PATH, B20_PATH, REPO, load


def _csv(tmp_path, lines, header="request_id,time_s,src,dst"):
    p = tmp_path / "r.csv"
    p.write_text("\n".join([header, *lines]) + "\n")
    return p


def test_request_direction_and_check():
    b = load(B1_PATH)
    assert Request("a", 0, 0, 5).direction() == 1
    assert Request("a", 0, 5, 0).direction() == -1
    assert Request("a", 0, 0, 10).check(b) == "floor outside the building"
    assert Request("a", 0, 3, 3).check(b) == "src = dst"
    assert Request("a", -1, 3, 4).check(b) == "negative time"
    assert Request("a", 0, 3, 4).check(b) is None


def test_tc007_csv_read_with_exact_header(tmp_path):
    b = load(B1_PATH)
    good = CsvRequestReader(_csv(tmp_path, ["1,0.0,0,5", "2,3.5,7,2"]), b).requests()
    assert good == [Request("1", 0.0, 0, 5), Request("2", 3.5, 7, 2)]
    with pytest.raises(ValueError, match="request_id,time_s,src,dst"):
        CsvRequestReader(_csv(tmp_path, ["1,0.0,0,5"], header="time,src,target"), b).requests()


def test_tc008_floor_outside_building_dropped_and_logged(tmp_path, caplog):
    reader = CsvRequestReader(_csv(tmp_path, ["1,0,0,5", "2,1,0,10", "3,2,-1,4"]), load(B1_PATH))
    assert [r.request_id for r in reader.requests()] == ["1"]
    assert reader.dropped == [(3, "floor outside the building"), (4, "floor outside the building")]
    assert caplog.text.count("floor outside the building") == 2


def test_tc009_same_source_and_target_dropped(tmp_path):
    reader = CsvRequestReader(_csv(tmp_path, ["1,0,3,3", "2,1,3,4"]), load(B1_PATH))
    assert [r.request_id for r in reader.requests()] == ["2"]
    assert reader.dropped == [(2, "src = dst")]


def test_bad_number_duplicate_id_and_column_count_dropped(tmp_path):
    reader = CsvRequestReader(_csv(tmp_path, ["1,x,0,5", "2,0,0,5", "2,1,0,6", "3,1,0", ",1,0,4"]),
                              load(B1_PATH))
    assert [r.request_id for r in reader.requests()] == ["2"]
    assert [reason for _, reason in reader.dropped] == [
        "non-numeric field", "duplicate request_id", "wrong number of columns", "empty request_id"]


def test_tc011_equal_times_keep_file_order(tmp_path):
    reader = CsvRequestReader(_csv(tmp_path, ["5,2.0,0,4", "3,2.0,0,7", "1,9.0,1,2", "9,2.0,6,1"]),
                              load(B1_PATH))
    assert [r.request_id for r in reader.requests()] == ["5", "3", "9", "1"]
    assert sort_requests([Request("b", 1, 0, 1), Request("a", 1, 0, 2)])[0].request_id == "b"


def _gen(profile="up_peak", rate=10.0, start=0.0, end=3600.0, share=0.85, seed=None):
    b = load(B20_PATH)
    if seed is not None:
        b = replace(b, seed=seed)
    return RequestGenerator(b, GeneratorConfig(start, end, profile, rate, share))


def _n_requests(profile, n=2000, share=0.8):
    """A window long enough for about n requests at 10 calls/min."""
    return _gen(profile, share=share, end=n * 6.0).requests()


def test_tc028_generated_lists_are_reproducible(tmp_path):
    files = [_gen("mixed", seed=42).write_csv(tmp_path / f"g{i}.csv") for i in range(10)]
    first = files[0].read_bytes()
    assert all(f.read_bytes() == first for f in files)
    reqs = _gen("mixed", seed=42).requests()
    assert boarding_draws(reqs, 42) == boarding_draws(reqs, 42)
    other = _gen("mixed", seed=43).write_csv(tmp_path / "g43.csv")
    assert other.read_bytes() != first


@pytest.mark.parametrize("profile, field", [("up_peak", "src"), ("down_peak", "dst")])
def test_tc029_tc030_peak_lobby_share(profile, field):
    reqs = _n_requests(profile)
    assert len(reqs) > 1500
    share = sum(getattr(r, field) == 0 for r in reqs) / len(reqs)
    assert 0.77 <= share <= 0.83


def test_tc031_inter_floor_uniform_sources():
    reqs = _n_requests("inter_floor")
    counts = Counter(r.src for r in reqs)
    assert sorted(counts) == list(range(20))
    n, k = len(reqs), 20
    chi2 = sum((counts[f] - n / k) ** 2 / (n / k) for f in range(k))
    assert chi2 < 36.19          # chi-square critical value, 19 degrees of freedom, p = 0.01


def test_profile_shares_sum_to_one_and_unknown_profile():
    for p in ("up_peak", "down_peak", "inter_floor", "mixed"):
        assert sum(_gen(p).shares()) == pytest.approx(1.0)
    assert _gen("up_peak").shares() == pytest.approx((0.85, 0.10, 0.05))
    with pytest.raises(ValueError):
        _gen("lunch")


@pytest.mark.parametrize("profile", ["up_peak", "down_peak", "inter_floor", "mixed"])
def test_tc032_window_order_floors_and_header(tmp_path, profile):
    g = _gen(profile, start=100.0, end=400.0, seed=42)
    reqs = g.requests()
    b = load(B20_PATH)
    assert reqs and all(100 <= r.time_s <= 400 for r in reqs)
    assert [r.time_s for r in reqs] == sorted(r.time_s for r in reqs)
    assert all(r.check(b) is None for r in reqs)
    path = g.write_csv(tmp_path / "out.csv")
    assert path.read_text().splitlines()[0] == ",".join(REQUEST_HEADER)
    assert CsvRequestReader(path, b).requests() == reqs        # reads back unchanged


def test_tc032_committed_request_lists_have_the_header():
    for path in (REPO / "data" / "requests").rglob("*.csv"):
        assert path.read_text().splitlines()[0] == ",".join(REQUEST_HEADER), path
