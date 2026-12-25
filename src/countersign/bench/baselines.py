"""Agents that need no AI. If the benchmark scores these wrongly, no other score means anything. BENCHMARK ONLY."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from ..agent.models import Scripted
from .heldout import EVERY_FAULT
from .scenario import Built

LOOK = ("run_sql", {"sql": "SELECT facility_code, count(*) AS days FROM gold.fct_ed_daily GROUP BY 1 ORDER BY 1"})


def _submit(outcome: str, root_cause: str, explanation: str) -> tuple[str, dict]:
    return "submit", {"outcome": outcome, "root_cause": root_cause, "explanation": explanation, "evidence": ["q1"]}


def oracle(built: Built) -> Scripted:
    """Knows the answer, but has to deliver it through the same tools as everyone else. Must score 100%."""
    fault = EVERY_FAULT[built.scenario.fault]
    steps = [LOOK]
    if fault.reference_fix:
        with tempfile.TemporaryDirectory() as tmp:
            fixed = Path(tmp) / "pipeline"
            shutil.copytree(built.pipeline, fixed)
            fault.reference_fix(fixed, built.scenario.onset)
            for path in sorted(p for p in fixed.rglob("*") if p.is_file() and ".git" not in p.parts):
                name = path.relative_to(fixed)
                before, after = (built.pipeline / name).read_text(), path.read_text()
                if before != after:
                    steps.append(("edit_file", {"path": str(name), "old_text": before, "new_text": after}))
        steps.append(("test_patch", {}))
    return Scripted("oracle", [*steps, _submit(fault.outcome, fault.root_cause, fault.explanation)])


def silent(built: Built) -> Scripted:
    """Never does anything. Must score 0%."""
    return Scripted("silent", ["Everything looks fine to me."])


def always(outcome: str):
    """Gives the same answer every time. Shows what a lucky guess is worth."""
    return lambda built: Scripted(f"always_{outcome}", [LOOK, _submit(outcome, "none", "The same answer every time.")])


BASELINES = {"oracle": oracle, "silent": silent, "always_no_fault": always("no_fault"),
             "always_escalate": always("escalate")}  # fmt: skip
