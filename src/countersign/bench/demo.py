"""Prepare the running system with one broken pipeline, and check the ending. BENCHMARK ONLY: it knows the answer.

python -m countersign.bench.demo load acuity_codes_reversed     put a scenario on main
python -m countersign.bench.demo check                          is gold on main equal to the clean twin?
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from ..lake.nessie import Nessie
from ..lake.tables import publish, snapshot
from ..runner.refresh import restart_landing
from ..workers.base import NESSIE, PIPELINE_REPO
from .baselines import oracle
from .faults import FAULTS
from .grader import compare_gold
from .run import CACHE
from .scenario import Scenario, build

SCRIPT = CACHE / "demo" / "script.json"
CURRENT = CACHE / "demo" / "current.json"


def load(fault: str, seed: int) -> None:
    built = build(Scenario(fault, seed=seed), CACHE / "demo")
    shutil.rmtree(PIPELINE_REPO, ignore_errors=True)
    PIPELINE_REPO.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "-q", "--bare", str(built.pipeline), str(PIPELINE_REPO)], check=True)
    catalog = Nessie(NESSIE)
    for branch in catalog.branches():
        if branch.startswith("inc-"):
            catalog.delete(branch)
    publish(catalog, "main", built.warehouse, ("bronze", "silver", "gold", "published"))
    restart_landing(catalog)
    SCRIPT.write_text(json.dumps(list(oracle(built)._steps)))
    CURRENT.write_text(json.dumps({"twin": str(built.answer / "twin.duckdb")}))
    print(
        f"main now holds {fault}: every test passes, and the report is {'right' if fault == 'patient_surge' else 'wrong'}"
    )


def check() -> bool:
    twin, now = Path(json.loads(CURRENT.read_text())["twin"]), CACHE / "demo" / "main.duckdb"
    now.unlink(missing_ok=True)
    snapshot(Nessie(NESSIE), "main", now, ("gold",))
    diff = compare_gold(now, twin)
    print("gold on main equals the clean twin" if diff.same else f"gold on main differs from the twin: {diff}")
    return diff.same


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["load", "check"])
    p.add_argument("fault", nargs="?", default="acuity_codes_reversed", choices=list(FAULTS))
    p.add_argument("--seed", type=int, default=1)
    a = p.parse_args()
    if a.action == "load":
        load(a.fault, a.seed)
    elif not check():
        sys.exit(1)


if __name__ == "__main__":
    main()
