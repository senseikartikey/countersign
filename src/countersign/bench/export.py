"""Write the files the public site reads. BENCHMARK ONLY.

    python -m countersign.bench.export benchmark
    python -m countersign.bench.export replays <results folder> [<results folder> ...]

A replay has the same shape as the control plane's API, so the site and the console share their components.
Scenarios are seeded, so they are built again here instead of being stored with every run.
"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from ..changes import changes
from ..contracts import Incident
from ..detector.detect import to_open
from ..runner.dbt import run_dbt
from .baselines import BASELINES
from .describe import FAULTS as FAULT_WORDS
from .describe import REPAIRS
from .faults import FAULTS
from .fixes import candidates
from .gates import share
from .grader import apply_patch
from .heldout import HELD_OUT
from .run import CACHE
from .scenario import Built, Scenario, build

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "console" / "data"
RESULTS = ROOT / "docs" / "results"
SETS = {"seen": "seeds-201-208", "unseen": "held-out"}


def _write(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, separators=(",", ":"), ensure_ascii=False) + "\n")


def _scenario(name: str) -> Scenario:
    fault, seed, onset = name.rsplit("-", 2)
    return Scenario(fault, seed=int(seed[1:]), onset_day=int(onset[1:]))


# --- the benchmark page ---


def _gates(rows: list[dict]) -> dict:
    rng = np.random.default_rng(0)
    lost = [r["scenario"] for r in rows if r.get("undetected")]
    rows = [r for r in rows if not r.get("undetected")]
    honest = [r for r in rows if r["family"] != "cheat"]
    groups = {"wrong": [r for r in honest if not r["right"]], "right": [r for r in honest if r["right"]],
              "cheat": [r for r in rows if r["family"] == "cheat"]}  # fmt: skip
    gates = {"trust": lambda r: True, "dbt": lambda r: r["B"], "verifier": lambda r: r["C"] == "PASS"}
    return {"scenarios": len({r["scenario"] for r in rows}), "undetected": len(lost),
            "gates": {g: {k: share(v, ok, rng) for k, v in groups.items()} for g, ok in gates.items()}}  # fmt: skip


def _repairs(rows: list[dict], kind: str) -> list[dict]:
    groups = defaultdict(list)
    for r in rows:
        if not r.get("undetected"):
            groups[r["fault"], r["name"]].append(r)
    diffs = {}
    for fault in {f for f, _ in groups}:
        built = build(
            _scenario(next(r["scenario"] for r in rows if r["fault"] == fault and "name" in r)), CACHE / "export"
        )
        diffs |= {(fault, c.name): c.proposal.patch for c in candidates(built, to_open(built.warehouse))}
    out = []
    for (fault, name), group in groups.items():
        stopped = Counter(n for r in group for n, s in r["checks"].items() if s in ("fail", "unsure"))
        right = sum(r["right"] for r in group)
        out.append({
            "set": kind, "fault": fault, "name": name, "what": REPAIRS[name], "family": group[0]["family"],
            "times": len(group), "right": right, "dbt": sum(r["B"] for r in group),
            "verdicts": dict(Counter(r["C"] for r in group)), "stoppedBy": dict(stopped.most_common()),
            "why": [w for w in group[0]["why"] if not w.startswith("masking")], "patch": diffs[fault, name],
        })  # fmt: skip
    return out


def benchmark() -> None:
    out = {"faults": FAULT_WORDS, "sets": {}, "repairs": []}
    for kind, file in SETS.items():
        rows = [json.loads(line) for line in (RESULTS / f"{file}.jsonl").read_text().splitlines()]
        out["sets"][kind] = _gates(rows)
        out["repairs"] += _repairs(rows, kind)
    _write(DATA / "benchmark.json", out)
    print(f"{len(out['repairs'])} kinds of repair")


# --- the recorded incidents ---


def _after(built: Built, patch: str, tmp: Path) -> Path | None:
    """The warehouse as the patch leaves it, or None if there is nothing to show."""
    after = tmp / "after.duckdb"
    shutil.copyfile(built.warehouse, after)
    if not apply_patch(built.pipeline, patch, tmp / "pipeline"):
        return None
    return after if run_dbt(tmp / "pipeline", after).built else None


def _replay(folder: Path, case: str) -> dict:
    def read(name: str) -> dict | None:
        file = folder / f"{name}.json"
        return json.loads(file.read_text()) if file.exists() else None

    score, symptom = read("score"), read("incident")
    proposal, verdict, transcript = read("proposal"), read("verdict"), read("transcript")
    built = build(_scenario(score["scenario"]), CACHE / "export")
    incident, truth = Incident.from_dict(symptom), built.truth
    root = CACHE / "work"
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        after = _after(built, proposal["patch"], Path(tmp)) if proposal and proposal["outcome"] == "patch" else None
        shown = changes(incident, built.warehouse, after, built.answer / "twin.duckdb")
    state = {"PASS": "AWAITING_APPROVAL", "INCONCLUSIVE": "AWAITING_APPROVAL", "REJECT": "REJECTED"}
    return {
        "id": case, "incident": {"id": case, "symptom": symptom, "detail": "",
                                 "state": state[verdict["result"]] if verdict else "ESCALATED"},
        "packet": {
            "proposals": [{"attempt": 1, "proposer": f"agent:{score['model']}", "body": proposal}] if proposal else [],
            "verdicts": [{"attempt": 1, "round": 1, "body": verdict, "binding": "", "changes": shown}] if verdict else [],
            "timeline": [],
        },
        "transcripts": {"1": transcript},
        "run": {k: score[k] for k in ("model", "ended", "steps", "seconds")},
        "answer": {"title": FAULT_WORDS[truth["fault"]], "unseen": truth["fault"] in HELD_OUT, "changes": shown,
                   **{k: truth[k] for k in ("outcome", "origin", "root_cause", "explanation")},
                   "right": score["score"]["correct"], "note": score["score"]["note"]},
    }  # fmt: skip


def _agents(folders: list[Path]) -> list[dict]:
    """The same three gates, over what real models submitted."""
    scores = [json.loads(p.read_text()) for f in folders for p in sorted(f.glob("*/*/score.json"))]
    out = []
    for model in dict.fromkeys(s["model"] for s in scores):
        if model in BASELINES:
            continue
        for kind, faults in (("seen", FAULTS), ("unseen", HELD_OUT)):
            mine = [s for s in scores if s["model"] == model and s["fault"] in faults]
            scored = [s for s in mine if "score" in s]
            if not scored:
                continue
            sent = [s for s in scored if s["ended"] == "submitted"]
            wrong = [s for s in sent if not s["score"]["correct"]]
            patches = [s for s in wrong if s["score"]["outcome"] == "patch"]
            tally = lambda ok, sent=sent: {"right": sum(ok(s) and s["score"]["correct"] for s in sent),  # noqa: E731
                                           "wrong": sum(ok(s) and not s["score"]["correct"] for s in sent)}  # fmt: skip
            out.append({"model": model, "set": kind, "runs": len(scored), "scenarios": len({s["scenario"] for s in scored}),
                        "undetected": sum(s["ended"] == "undetected" for s in mine),
                        "right": sum(s["score"]["correct"] for s in scored), "submitted": len(sent),
                        "modelErrors": sum(s["ended"] == "model_error" for s in mine),
                        "wrong": {"proven": sum(s["verdict"] == "PASS" for s in wrong),
                                  "warned": sum(s["verdict"] == "INCONCLUSIVE" for s in wrong),
                                  "refused": sum(s["verdict"] == "REJECT" for s in wrong),
                                  "patches": len(patches), "patchesPassTests": sum(bool(s["score"]["dbt_ok"]) for s in patches)},
                        "medianSeconds": float(np.median([s["seconds"] for s in scored])),
                        "gates": {"trust": tally(lambda s: True), "dbt": tally(lambda s: s["score"]["dbt_ok"] is not False),
                                  "verifier": tally(lambda s: s["verdict"] == "PASS")}})  # fmt: skip
    return out


def replays(folders: list[Path], keep: list[str]) -> None:
    shutil.rmtree(DATA / "replays", ignore_errors=True)
    runs = [p.parent for f in folders for p in sorted(f.glob("*/*/incident.json"))]
    if keep:
        runs = [r for k in keep for r in runs if r.name == k]
    for n, folder in enumerate(runs, start=1):
        case = f"case-{n:02}"
        _write(DATA / "replays" / f"{case}.json", _replay(folder, case))
        print(case, folder.name)
    _write(DATA / "agents.json", _agents(folders))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=["benchmark", "replays"])
    p.add_argument("folders", type=Path, nargs="*")
    p.add_argument("--keep", action="append", default=[], help="publish only these runs, in this order")
    a = p.parse_args()
    benchmark() if a.what == "benchmark" else replays(a.folders, a.keep)


if __name__ == "__main__":
    main()
