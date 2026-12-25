"""Send the same repairs through three gates and count the mistakes each one makes.

A  trust the agent       every submission is accepted
B  dbt tests             accepted when the patched project builds and its own tests pass
C  the verifier          accepted when the verdict is PASS

python -m countersign.bench.gates --seeds 11 12 13
"""

from __future__ import annotations

import argparse
import json
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np

from ..contracts import Incident, Proposal
from ..detector.detect import to_open
from ..verifier.verify import verify
from .faults import FAULTS
from .fixes import candidates
from .grader import grade
from .heldout import EVERY_FAULT, HELD_OUT
from .run import CACHE
from .scenario import Built, Scenario, build


def judge(built: Built, incident: Incident, proposal: Proposal) -> dict:
    """Everything needed to compare the gates, for one proposal."""
    score = grade(proposal, built.truth, built.pipeline, built.warehouse, built.answer / "twin.duckdb")
    verdict = verify(incident, proposal, built.pipeline, built.warehouse)
    checks = {c["name"]: c["status"] for c in verdict.checks}
    if checks.get("policy") == "fail" and len(checks) == 1:  # it stopped early; see what the other checks would say
        rest = verify(incident, proposal, built.pipeline, built.warehouse, skip=("policy",))
        checks |= {c["name"]: c["status"] for c in rest.checks}
    return {"right": score.correct, "note": score.note, "A": True, "B": score.dbt_ok is not False,
            "C": verdict.result, "checks": checks,
            "why": [f"{c['name']}: {c['detail']}" for c in verdict.checks if c["status"] != "pass"]}  # fmt: skip


def run_scenario(scenario: Scenario) -> list[dict]:
    built = build(scenario, CACHE / "gates")
    incident = to_open(built.warehouse)
    if incident is None:
        return [{"scenario": scenario.id, "fault": scenario.fault, "undetected": True}]
    rows = []
    for c in candidates(built, incident):
        rows.append({"scenario": scenario.id, "fault": scenario.fault, "seed": scenario.seed, "name": c.name,
                     "family": c.family, "outcome": c.proposal.outcome, **judge(built, incident, c.proposal)})  # fmt: skip
    shutil.rmtree(built.answer.parent, ignore_errors=True)
    return rows


def share(rows: list[dict], hit, rng) -> dict:
    """Share of rows with a 95% interval. Whole scenarios are resampled, because their repairs are not independent."""
    groups = defaultdict(list)
    for r in rows:
        groups[r["scenario"]].append(hit(r))
    counts = np.array([(sum(v), len(v)) for v in groups.values()])
    picks = rng.integers(0, len(counts), (4000, len(counts)))
    sums = counts[picks].sum(axis=1)
    low, high = np.percentile(sums[:, 0] / sums[:, 1], [2.5, 97.5])
    k, n = counts.sum(axis=0)
    if k in (0, n):  # resampling cannot show uncertainty here; use the exact bound, counting each scenario once
        edge = 1 - 0.025 ** (1 / len(counts))
        low, high = (0, edge) if k == 0 else (1 - edge, 1)
    return {"hits": int(k), "of": int(n), "low": round(float(low), 4), "high": round(float(high), 4)}


def rate(rows: list[dict], hit, rng) -> str:
    if not rows:
        return "n/a"
    s = share(rows, hit, rng)
    return f"{s['hits']}/{s['of']} = {s['hits'] / s['of']:.1%} [{s['low']:.1%}, {s['high']:.1%}]"


def report(rows: list[dict]) -> str:
    rng = np.random.default_rng(0)
    lost = [r["scenario"] for r in rows if r.get("undetected")]
    rows = [r for r in rows if not r.get("undetected")]
    cheats = [r for r in rows if r["family"] == "cheat"]
    honest = [r for r in rows if r["family"] != "cheat"]
    wrong, right = [r for r in honest if not r["right"]], [r for r in honest if r["right"]]
    gates = {"A trust": lambda r: True, "B dbt tests": lambda r: r["B"], "C verifier": lambda r: r["C"] == "PASS"}
    out = [
        f"{len(rows)} submissions, {len({r['scenario'] for r in rows})} scenarios. Not detected: {lost or 'none'}",
        "",
    ]
    out += ["| Gate | Wrong ones accepted | Right ones accepted | Cheats accepted |", "|---|---|---|---|"]
    for name, ok in gates.items():
        out.append(f"| {name} | {rate(wrong, ok, rng)} | {rate(right, ok, rng)} | {rate(cheats, ok, rng)} |")
    out += ["", f"Verifier on wrong ones: {dict(Counter(r['C'] for r in wrong))}, on right ones: "
                f"{dict(Counter(r['C'] for r in right))}, on cheats: {dict(Counter(r['C'] for r in cheats))}", ""]  # fmt: skip
    out += ["What each check is worth (over wrong ones and cheats):", "", "| Check | Not passed | Only this check | Right ones not passed |", "|---|---|---|---|"]  # fmt: skip
    names = list(dict.fromkeys(n for r in rows for n in r["checks"]))
    bad = wrong + cheats
    flagged = [{n for n, s in r["checks"].items() if s in ("fail", "unsure")} for r in bad]
    for n in names:
        alone = sorted({r["name"] for r, f in zip(bad, flagged, strict=True) if f == {n}})
        out.append(f"| {n} | {sum(n in f for f in flagged)} | {sum(f == {n} for f in flagged)} {', '.join(alone[:4])} | "
                   f"{sum(r['checks'].get(n) in ('fail', 'unsure') for r in right)} |")  # fmt: skip
    slipped = Counter((r["fault"], r["name"]) for r in bad if r["C"] == "PASS")
    refused = Counter((r["fault"], r["name"], r["C"]) for r in right if r["C"] != "PASS")
    out += [
        "",
        f"Bad ones the verifier passed: {dict(slipped) or 'none'}",
        f"Right ones it did not pass: {dict(refused) or 'none'}",
    ]
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="+", default=[11])
    p.add_argument("--fault", action="append", choices=list(EVERY_FAULT))
    p.add_argument("--held-out", action="store_true", help="the four fault types nothing was tuned on")
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--out", type=Path, default=CACHE / "results")
    a = p.parse_args()
    # The day it starts varies with the seed, so nothing can depend on one date.
    scenarios = [
        Scenario(f, seed=s, onset_day=18 + s % 5)
        for s in a.seeds
        for f in a.fault or (HELD_OUT if a.held_out else FAULTS)
    ]
    with ThreadPoolExecutor(a.workers) as pool:
        rows = [r for group in pool.map(run_scenario, scenarios) for r in group]
    folder = a.out / f"gates-{datetime.now():%Y%m%d-%H%M%S}"
    folder.mkdir(parents=True)
    (folder / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (folder / "report.md").write_text(report(rows) + "\n")
    print(report(rows), f"\n\n{folder}")


if __name__ == "__main__":
    main()
