"""Output CSV and run summary (EDD-Simulator §2.7 Output and Metrics, doc 08)."""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

from .engine import Event, RunResult

OUTPUT_HEADER = ["request_id", "time_s", "src", "dst", "elevator_id", "event", "floor"]
_KIND_ORDER = {"ASSIGN": 0, "PICKUP": 1, "DROPOFF": 2}


def natural_key(text: str) -> tuple:
    """R2 < R10 < R10.1 (request IDs compared by their numbers)."""
    return tuple(int(p) if p.isdigit() else p for p in re.split(r"(\d+)", text))


class OutputWriter:
    """EventListener collecting one row per event; writes the sorted CSV and the
    summary in close(). Rows: time_s, then ASSIGN < PICKUP < DROPOFF, then request_id."""

    def __init__(self, output_dir: str | Path, run_name: str):
        self.output_dir = Path(output_dir)
        self.run_name = run_name
        self.events: list[Event] = []

    def on_event(self, event: Event) -> None:
        self.events.append(event)

    def on_step(self, state) -> None:
        pass

    @property
    def csv_path(self) -> Path:
        return self.output_dir / f"{self.run_name}.output.csv"

    @property
    def summary_path(self) -> Path:
        return self.output_dir / f"{self.run_name}.summary.json"

    def close(self, summary: dict) -> tuple[Path, Path]:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        rows = sorted(self.events, key=lambda e: (round(e.time_s, 2), _KIND_ORDER[e.kind],
                                                  natural_key(e.request.request_id)))
        with self.csv_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(OUTPUT_HEADER)
            for e in rows:
                w.writerow(e.to_row())
        self.summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        return self.csv_path, self.summary_path


class MetricsCollector:
    """Per-passenger totals from the original call to the last arrival (doc 05)."""

    def __init__(self):
        self.events: list[Event] = []

    def on_event(self, event: Event) -> None:
        self.events.append(event)

    def on_step(self, state) -> None:
        pass

    def summary(self, result: RunResult, run_config: str, seed: int, method: str) -> dict:
        done = [p for p in result.passengers if p.arrival_s is not None]
        totals = sorted(p.waiting_time() for p in done)
        waits = [p.pickup_s - p.original_call_s for p in done]
        rides = [p.arrival_s - p.pickup_s for p in done]
        n = len(totals)

        def r2(x: float) -> float:
            return round(x, 2)

        p95 = totals[max(0, math.ceil(0.95 * n) - 1)] if n else 0.0
        return {
            "schema_version": "1.0",
            "run_config": run_config,
            "seed": seed,
            "allocator": method,
            "requests": len(result.requests),
            "passengers": sum(1 for r in result.requests if r.retry_of is None),
            "retries": [{"request_id": a, "retry_of": b} for a, b in result.retries],
            "metrics": {
                "total_s": r2(sum(totals)),
                "mean_total_s": r2(sum(totals) / n) if n else 0.0,
                "max_total_s": r2(totals[-1]) if n else 0.0,
                "p95_total_s": r2(p95),
                "mean_wait_s": r2(sum(waits) / n) if n else 0.0,
                "mean_ride_s": r2(sum(rides) / n) if n else 0.0,
            },
        }
