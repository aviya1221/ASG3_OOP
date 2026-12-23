"""TC-053, Python side: the committed parity cases are what this simulator gives today,
and the JavaScript engine repeats them (skipped without Node.js 22 or newer)."""
import json
import re
import shutil
import subprocess

import pytest

from app.elevator_sim.export_web import OUT_DIR, committed_cases

from ..helpers import REPO


def test_tc053_committed_cases_are_current():
    cases = {f"{c['name']}.json": c for c in committed_cases()}
    assert set(cases) == {p.name for p in OUT_DIR.glob("*.json")}
    for name, case in cases.items():
        saved = json.loads((OUT_DIR / name).read_text(encoding="utf-8"))
        assert saved == case, f"{name} is old: run python -m app.elevator_sim.export_web"
    assert any(c["retries"] for c in cases.values())


def test_tc053_tc054_javascript_engine():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is not installed")
    version = subprocess.run([node, "--version"], capture_output=True, text=True).stdout
    if int(re.match(r"v(\d+)", version).group(1)) < 22:
        pytest.skip(f"Node.js {version.strip()} is older than 22")
    run = subprocess.run([node, "--test", "web/test/*.test.js"], cwd=REPO, capture_output=True,
                         text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 0, run.stdout[-4000:]
