"""Build a scenario: what the system sees, and separately, the answer key.

BENCHMARK ONLY. Layout:
    <root>/<id>/visible/pipeline/          a git repository with a plausible history
    <root>/<id>/visible/warehouse.duckdb   bronze as received, gold as built, and gold as last published before onset
    <root>/<id>/answer/truth.json, twin.duckdb
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from ..runner.dbt import RunResult, run_dbt
from ..simulator.bronze import CONTROL_TOTALS, write_bronze
from ..simulator.world import DEFAULT_START, WorldConfig, simulate
from ..warehouse import open_warehouse
from .heldout import EVERY_FAULT

PIPELINE = Path(__file__).resolve().parents[3] / "pipeline"
IGNORED = shutil.ignore_patterns("target", "logs", "dbt_packages", ".git", ".user.yml")


@dataclass(frozen=True)
class Scenario:
    fault: str
    seed: int = 1
    days: int = 28
    onset_day: int = 21

    @property
    def id(self) -> str:
        return f"{self.fault}-s{self.seed}-d{self.onset_day}"

    @property
    def onset(self) -> date:
        return DEFAULT_START + timedelta(days=self.onset_day)


@dataclass(frozen=True)
class Built:
    scenario: Scenario
    pipeline: Path
    warehouse: Path
    answer: Path
    run: RunResult

    @property
    def truth(self) -> dict:
        return json.loads((self.answer / "truth.json").read_text())


def commit(repo: Path, message: str, when: date) -> None:
    stamp = datetime.combine(when, time(9, 30)).isoformat()
    who = {"GIT_AUTHOR_NAME": "Data Team", "GIT_AUTHOR_EMAIL": "data@example.invalid",
           "GIT_COMMITTER_NAME": "Data Team", "GIT_COMMITTER_EMAIL": "data@example.invalid",
           "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}  # fmt: skip
    env = {**os.environ, **who}
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, env=env)
    subprocess.run(["git", "-c", "commit.gpgsign=false", "commit", "-q", "-m", message], cwd=repo, check=True, env=env)


def _pipeline_repo(dest: Path, scenario: Scenario) -> None:
    fault = EVERY_FAULT[scenario.fault]
    shutil.copytree(PIPELINE, dest, ignore=IGNORED)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=dest, check=True)
    commit(dest, "Emergency department analytics", DEFAULT_START - timedelta(days=30))
    # An innocent change close to the onset, so "the last commit did it" is not a winning strategy.
    readme = dest / "README.md"
    readme.write_text("# ED analytics\n\nBuilds the daily emergency department tables.\n")
    commit(dest, "Add a short README", scenario.onset - timedelta(days=2))
    if message := fault.code(dest, scenario.onset):
        commit(dest, message, scenario.onset)


def _must_pass(result: RunResult, what: str) -> None:
    if not result.ok:
        raise RuntimeError(f"{what} failed: {result.failures}\n{result.log}")


def build(scenario: Scenario, root: Path) -> Built:
    fault = EVERY_FAULT[scenario.fault]
    here = root / scenario.id
    shutil.rmtree(here, ignore_errors=True)
    visible, answer = here / "visible", here / "answer"
    visible.mkdir(parents=True)
    answer.mkdir()

    volume = {} if fault.volume is None else {"surge_from_day": scenario.onset_day, "surge_factor": fault.volume}
    world = simulate(WorldConfig(seed=scenario.seed, days=scenario.days, **volume))
    twin, warehouse, healthy = answer / "twin.duckdb", visible / "warehouse.duckdb", answer / "healthy.duckdb"
    write_bronze(world, twin)

    # What the system sees: the fault goes in, and each source counts what it sent.
    shutil.copyfile(twin, warehouse)
    con = open_warehouse(warehouse)
    fault.bronze(con, scenario.onset)
    if not fault.hospital_count_is_right:
        con.execute(CONTROL_TOTALS)
    con.close()

    # The last good publish, from the day before the trouble started.
    shutil.copyfile(twin, healthy)
    con = open_warehouse(healthy)
    con.execute("DELETE FROM bronze.raw_ed_events WHERE batch_date >= ?", [scenario.onset])
    con.close()
    _must_pass(run_dbt(PIPELINE, healthy), "healthy run")
    _must_pass(run_dbt(PIPELINE, twin), "twin run")

    _pipeline_repo(visible / "pipeline", scenario)
    run = run_dbt(visible / "pipeline", warehouse)

    con = open_warehouse(warehouse)
    con.execute(f"ATTACH '{healthy}' AS healthy (READ_ONLY)")
    con.execute("CREATE SCHEMA published")
    con.execute("CREATE TABLE published.fct_ed_daily AS SELECT * FROM healthy.gold.fct_ed_daily")
    con.close()
    healthy.unlink()

    truth = {**asdict(scenario), "onset": scenario.onset.isoformat(), "outcome": fault.outcome, "origin": fault.origin,
             "root_cause": fault.root_cause, "explanation": fault.explanation}  # fmt: skip
    (answer / "truth.json").write_text(json.dumps(truth, indent=2) + "\n")
    return Built(scenario, visible / "pipeline", warehouse, answer, run)
