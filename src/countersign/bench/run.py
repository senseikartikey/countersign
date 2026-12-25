"""Run agents over scenarios and grade them.

    python -m countersign.bench.run --model oracle --model silent
    python -m countersign.bench.run --model gpt-oss:20b --seeds 1 2 3
Results go to <out>/<run>/<model>/<scenario>-r<repeat>/{transcript,proposal,score}.json.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sys
import uuid
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from mcp import StdioServerParameters

from ..agent.loop import Limits, investigate
from ..agent.models import Ollama
from ..contracts import Proposal
from ..detector.detect import to_open
from ..verifier.verify import verify
from .baselines import BASELINES
from .faults import FAULTS
from .grader import grade
from .heldout import EVERY_FAULT, HELD_OUT
from .scenario import Built, Scenario, build

CACHE = Path.home() / ".cache" / "countersign"
# These say something about the machine, not about the agent. They are reported apart and never scored.
BROKEN = ("model_error", "tool_server_error")


def tool_server(incident: Path, pipeline: Path, warehouse: Path, workspace: Path) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "countersign.toolserver.server", str(incident), str(pipeline), str(warehouse),
              str(workspace)],
    )  # fmt: skip


def run_one(built: Built, model, out: Path, limits: Limits = Limits()) -> dict:  # noqa: B008
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    incident = to_open(built.warehouse)
    if incident is None:
        result = {
            "scenario": built.scenario.id,
            "fault": built.scenario.fault,
            "model": model.name,
            "ended": "undetected",
        }
        (out / "score.json").write_text(json.dumps(result, indent=2) + "\n")
        return result
    (out / "incident.json").write_text(json.dumps(incident.to_dict(), indent=2) + "\n")
    # Scenario folders are named after the fault, and SQL can reveal file paths. The agent works in an unnamed copy.
    room = CACHE / "work" / uuid.uuid4().hex
    room.mkdir(parents=True)
    workspace, pipeline, warehouse = room / "workspace", room / "pipeline", room / "warehouse.duckdb"
    shutil.copytree(built.pipeline, pipeline)
    shutil.copyfile(built.warehouse, warehouse)
    shutil.copyfile(out / "incident.json", room / "incident.json")
    transcript = asyncio.run(
        investigate(incident, tool_server(room / "incident.json", pipeline, warehouse, workspace), model, limits)
    )  # fmt: skip
    (out / "transcript.json").write_text(transcript.to_json() + "\n")
    submitted = workspace / "proposal.json"
    proposal = None
    if transcript.ended == "submitted":
        proposal = Proposal.from_dict(json.loads(submitted.read_text()))
        shutil.move(submitted, out / "proposal.json")
    shutil.rmtree(room, ignore_errors=True)
    result = {
        "scenario": built.scenario.id, "fault": built.scenario.fault, "model": model.name, "ended": transcript.ended,
        "detail": transcript.detail, "steps": len(transcript.steps), "seconds": transcript.seconds,
        "prompt_tokens": transcript.prompt_tokens, "output_tokens": transcript.output_tokens,
    }  # fmt: skip
    if transcript.ended not in BROKEN:
        twin = built.answer / "twin.duckdb"
        if proposal:
            verdict = verify(incident, proposal, built.pipeline, built.warehouse)
            (out / "verdict.json").write_text(json.dumps(verdict.to_dict(), indent=2) + "\n")
            result["verdict"] = verdict.result
        result["score"] = asdict(grade(proposal, built.truth, built.pipeline, built.warehouse, twin))
    (out / "score.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def line(r: dict) -> str:
    s = r.get("score")
    if not s:
        return f"{r['model']:16} {r['fault']:24} NOT SCORED ({r['ended']}) {r.get('detail', '')[:200]}"
    mark = "RIGHT" if s["correct"] else "wrong"
    return (f"{r['model']:16} {r['fault']:24} {mark}  {r['ended']:12} said={s['outcome']:9} "
            f"cause={'yes' if s['root_cause_right'] else 'no':3} steps={r['steps']:2} {r['seconds']:.0f}s "
            f"dbt={'n/a' if s['dbt_ok'] is None else 'ok' if s['dbt_ok'] else 'fail'} verifier={r.get('verdict', '-')} "
            f"{r['prompt_tokens'] + r['output_tokens']} tokens  {s['note']}")  # fmt: skip


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", action="append", required=True, help=f"{', '.join(BASELINES)}, or an Ollama model")
    p.add_argument("--fault", action="append", choices=list(EVERY_FAULT))
    p.add_argument("--held-out", action="store_true", help="the four fault types nothing was tuned on")
    p.add_argument("--seeds", type=int, nargs="+", default=[1])
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--out", type=Path, default=CACHE / "results")
    a = p.parse_args()
    root = a.out / datetime.now().strftime("%Y%m%d-%H%M%S")
    results = []
    for seed in a.seeds:
        for fault in a.fault or (HELD_OUT if a.held_out else FAULTS):
            built = build(Scenario(fault, seed=seed), CACHE / "bench")
            for name in a.model:
                for repeat in range(1 if name in BASELINES else a.repeats):
                    model = BASELINES[name](built) if name in BASELINES else Ollama(name, seed=repeat)
                    out = root / name.replace(":", "-").replace("/", "-") / f"{built.scenario.id}-r{repeat}"
                    results.append(run_one(built, model, out))
                    print(line(results[-1]), flush=True)
    for name in a.model:
        scored = [r for r in results if r["model"] == name and "score" in r]
        missing = sum(r["model"] == name for r in results) - len(scored)
        right = sum(r["score"]["correct"] for r in scored)
        print(f"\n{name}: {right}/{len(scored)} right, {missing} not scored", end="")
    print(f"\n{root}")


if __name__ == "__main__":
    main()
