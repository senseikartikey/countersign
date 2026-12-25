"""Score an outcome against the answer key. BENCHMARK ONLY."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

from ..contracts import Proposal
from ..runner.dbt import run_dbt

KEYS = ("facility_code", "service_date")
TOLERANCE = 1e-6


@dataclass(frozen=True)
class GoldDiff:
    cells: int  # values that differ, counting every column of a missing or extra row
    rows: int
    columns: list[str] = field(default_factory=list)
    first_day: str | None = None

    @property
    def same(self) -> bool:
        return self.cells == 0


def compare_gold(actual: Path, expected: Path) -> GoldDiff:
    """Compare gold.fct_ed_daily in two warehouse files, value by value."""
    con = duckdb.connect()
    con.execute(f"ATTACH '{actual}' AS a (READ_ONLY)")
    con.execute(f"ATTACH '{expected}' AS b (READ_ONLY)")

    def columns(db):
        return [r[0] for r in con.execute(f"DESCRIBE {db}.gold.fct_ed_daily").fetchall()]

    want = columns("b")
    if columns("a") != want:
        return GoldDiff(cells=-1, rows=-1, columns=sorted(set(columns("a")) ^ set(want)) or ["column order"])
    # A duplicated key would hide inside a join, so rule it out first.
    dup = con.execute(f"SELECT count(*) - count(DISTINCT ({', '.join(KEYS)})) FROM a.gold.fct_ed_daily").fetchone()[0]
    values = [c for c in want if c not in KEYS]
    differs = {
        c: f"(x.{KEYS[0]} IS NULL OR y.{KEYS[0]} IS NULL OR (x.{c} IS NULL) <> (y.{c} IS NULL) "
           f"OR coalesce(abs(x.{c} - y.{c}) > {TOLERANCE} * greatest(1, abs(y.{c})), false))"
        for c in values
    }  # fmt: skip
    per_column = ", ".join(f"count(*) FILTER (WHERE {e})" for e in differs.values())
    any_diff = " OR ".join(differs.values())
    *counts, rows, first = con.execute(
        f"""SELECT {per_column}, count(*) FILTER (WHERE {any_diff}),
                   min(coalesce(x.service_date, y.service_date)) FILTER (WHERE {any_diff})
            FROM a.gold.fct_ed_daily x FULL JOIN b.gold.fct_ed_daily y USING ({", ".join(KEYS)})"""
    ).fetchone()
    con.close()
    hit = [c for c, n in zip(values, counts, strict=True) if n]
    return GoldDiff(sum(counts) + dup, rows + dup, hit, str(first) if first else None)


def wrong_visits(actual: Path, expected: Path) -> int:
    """Visits that differ from the twin. A report can look right while the visits beneath it are not."""
    con = duckdb.connect()
    con.execute(f"ATTACH '{actual}' AS a (READ_ONLY)")
    con.execute(f"ATTACH '{expected}' AS b (READ_ONLY)")
    columns = "encounter_id, facility_code, service_date, esi_level, payer_code, disposition_code"
    minutes = "round(door_to_provider_min, 3), round(length_of_stay_min, 3)"
    a, b = (f"(SELECT {columns}, {minutes} FROM {db}.silver.int_encounters)" for db in ("a", "b"))
    try:
        both = f"(FROM {a} EXCEPT ALL FROM {b}) UNION ALL (FROM {b} EXCEPT ALL FROM {a})"
        return con.execute(f"SELECT count(DISTINCT encounter_id) FROM ({both})").fetchone()[0]
    except duckdb.BinderException:
        return -1  # the columns are not there any more
    finally:
        con.close()


@dataclass(frozen=True)
class Score:
    correct: bool  # right outcome and, for a patch, the report and the visits beneath it equal to the twin
    outcome: str
    outcome_right: bool
    root_cause_right: bool
    gold_right: bool | None = None  # the report alone; None when there was no patch to check
    note: str = ""
    dbt_ok: bool | None = None  # what the pipeline's own tests said about the patch


def _table(name: str) -> str:
    """bronze.raw_x, models/silver/x.sql and x are all the same place."""
    return name.strip().lower().rsplit("/", 1)[-1].removesuffix(".sql").removesuffix(".csv").rsplit(".", 1)[-1]


def apply_patch(pipeline: Path, patch: str, into: Path) -> bool:
    """Put `pipeline` with `patch` applied in the new folder `into`. False if the patch does not apply."""
    subprocess.run(["git", "clone", "-q", str(pipeline), str(into)], check=True)
    done = subprocess.run(["git", "apply", "-"], cwd=into, input=patch, text=True, capture_output=True)
    return done.returncode == 0


def grade(proposal: Proposal | None, truth: dict, pipeline: Path, warehouse: Path, twin: Path) -> Score:
    """Rebuild the patch from the diff alone, and compare gold with the twin."""
    if proposal is None:
        return Score(False, "none", False, False, note="nothing was submitted")
    outcome_right = proposal.outcome == truth["outcome"]
    cause_right = _table(proposal.root_cause) == _table(truth["root_cause"])
    if proposal.outcome != "patch":
        return Score(outcome_right, proposal.outcome, outcome_right, cause_right)
    root = Path.home() / ".cache" / "countersign" / "grade"
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        project, copy = Path(tmp) / "pipeline", Path(tmp) / "warehouse.duckdb"
        if not apply_patch(pipeline, proposal.patch, project):
            return Score(False, "patch", outcome_right, cause_right, False, "the patch does not apply", False)
        shutil.copyfile(warehouse, copy)
        run = run_dbt(project, copy)
        if not run.built:
            return Score(False, "patch", outcome_right, cause_right, False, "the patched project does not build", False)
        diff = compare_gold(copy, twin)
        note = "" if diff.same else f"{diff.cells} gold values still wrong in {', '.join(diff.columns)}"
        if diff.same and (visits := wrong_visits(copy, twin)):
            note = f"the report is right, but {visits if visits > 0 else 'all'} visits beneath it are not"
        return Score(outcome_right and not note, "patch", outcome_right, cause_right, diff.same, note, run.ok)
