"""Request source: the request list reader and the request generator.

EDD-Generator (§2.2 Request Source). Formats and the traffic model: doc 08.
"""
from __future__ import annotations

import csv
import logging
import random
from dataclasses import dataclass
from pathlib import Path

from .config import Building, GeneratorConfig

log = logging.getLogger(__name__)

REQUEST_HEADER = ["request_id", "time_s", "src", "dst"]
PROFILES = ("up_peak", "down_peak", "inter_floor", "mixed")


@dataclass(frozen=True)
class Request:
    request_id: str
    time_s: float
    src: int
    dst: int
    retry_of: str | None = None   # project-only link (run summary), never in the CSV

    def direction(self) -> int:
        return 1 if self.dst > self.src else -1

    def check(self, building: Building) -> str | None:
        """Reason the request is invalid, or None."""
        if not building.has_floor(self.src) or not building.has_floor(self.dst):
            return "floor outside the building"
        if self.src == self.dst:
            return "src = dst"
        if self.time_s < 0:
            return "negative time"
        return None


def sort_requests(requests: list[Request]) -> list[Request]:
    """Stable sort by call time: equal times keep file order (REQ-14)."""
    return sorted(requests, key=lambda r: r.time_s)


class CsvRequestReader:
    """Reads `request_id,time_s,src,dst`; drops and logs bad rows."""

    def __init__(self, path: str | Path, building: Building):
        self.path = Path(path)
        self.building = building
        self.dropped: list[tuple[int, str]] = []   # (line number, reason)

    def requests(self) -> list[Request]:
        out, seen = [], set()
        with self.path.open(newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header != REQUEST_HEADER:
                raise ValueError(f"{self.path}: header must be {','.join(REQUEST_HEADER)}")
            for line_no, row in enumerate(reader, start=2):
                reason = None
                if len(row) != 4:
                    reason = "wrong number of columns"
                else:
                    rid = row[0].strip()
                    try:
                        req = Request(rid, float(row[1]), int(row[2]), int(row[3]))
                    except ValueError:
                        reason = "non-numeric field"
                    else:
                        if not rid:
                            reason = "empty request_id"
                        elif rid in seen:
                            reason = "duplicate request_id"
                        else:
                            reason = req.check(self.building)
                if reason:
                    self.dropped.append((line_no, reason))
                    log.warning("%s line %d dropped: %s", self.path, line_no, reason)
                    continue
                seen.add(req.request_id)
                out.append(req)
        return sort_requests(out)


class RequestGenerator:
    """Poisson arrivals with call-type shares per profile (doc 08, REQ-41..48)."""

    def __init__(self, building: Building, config: GeneratorConfig):
        if config.profile not in PROFILES:
            raise ValueError(f"unknown profile {config.profile!r}")
        self.building = building
        self.config = config

    def shares(self) -> tuple[float, float, float]:
        """(incoming, outgoing, inter-floor) probabilities of the profile."""
        s = self.config.lobby_share
        return {
            "up_peak": (s, 2 / 3 * (1 - s), 1 / 3 * (1 - s)),
            "down_peak": (2 / 3 * (1 - s), s, 1 / 3 * (1 - s)),
            "inter_floor": (0.0, 0.0, 1.0),
            "mixed": (0.45, 0.45, 0.10),
        }[self.config.profile]

    def _floors(self, rng: random.Random, call_type: int) -> tuple[int, int]:
        lobby = self.building.lobby
        floors = list(self.building.floors)
        others = [f for f in floors if f != lobby]
        while True:
            if call_type == 0:                      # incoming
                src, dst = lobby, rng.choice(others)
            elif call_type == 1:                    # outgoing
                src, dst = rng.choice(others), lobby
            elif self.config.profile == "inter_floor":   # lobby included
                src = rng.choice(floors)
                dst = rng.choice([f for f in floors if f != src])
            else:                                   # inter-floor, lobby excluded
                src = rng.choice(others)
                dst = rng.choice([f for f in others if f != src])
            if self.building.any_car_serves(src, dst):   # contract rule 6
                return src, dst

    def requests(self) -> list[Request]:
        cfg = self.config
        rng = random.Random(self.building.seed)
        rate_per_s = cfg.arrivals_per_minute / 60.0
        shares = self.shares()
        out, t = [], cfg.start_s
        while True:
            t += rng.expovariate(rate_per_s)        # 1. gap
            if t >= cfg.end_s:
                break
            u = rng.random()                         # 2. call type
            call_type = 0 if u < shares[0] else (1 if u < shares[0] + shares[1] else 2)
            src, dst = self._floors(rng, call_type)  # 3. floors
            # 2 decimals, as written to the CSV, so a written list reads back unchanged
            out.append(Request(f"R{len(out) + 1}", round(t, 2), src, dst))
        return out

    def write_csv(self, path: str | Path, requests: list[Request] | None = None) -> Path:
        return write_requests_csv(path, self.requests() if requests is None else requests)


def write_requests_csv(path: str | Path, requests: list[Request]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(REQUEST_HEADER)
        for r in requests:
            w.writerow([r.request_id, f"{r.time_s:.2f}", r.src, r.dst])
    return path


def boarding_draws(requests: list[Request], seed: int) -> dict[str, tuple[float, float]]:
    """Two standard-normal values (board, leave) per request, in list order,
    from Random(seed + 1), so every method sees the same passengers (doc 08)."""
    rng = random.Random(seed + 1)
    return {r.request_id: (rng.gauss(0.0, 1.0), rng.gauss(0.0, 1.0)) for r in requests}
