"""Everything the agent can do. It works on private copies, so nothing here can touch the real pipeline or data.

Tool descriptions are the docstrings; the model reads them. Errors come back as text so the model can correct itself.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from ..contracts import Incident, Proposal
from ..runner.dbt import run_dbt
from .sql import SqlRejected, query

MAX_FILE = 12_000
OUTCOMES = ("patch", "escalate", "no_fault")


class ToolError(ValueError):
    """Something the model can fix by calling the tool differently."""


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


class Toolbox:
    NAMES = (
        "list_tables", "describe_table", "run_sql", "compare_periods", "list_files", "read_file", "code_history",
        "edit_file", "undo_edits", "test_patch", "submit",
    )  # fmt: skip

    def __init__(self, incident: Incident, pipeline: Path, warehouse: Path, workspace: Path):
        self.incident = incident
        self.original = warehouse
        self.output = workspace / "proposal.json"  # written here, by the tool server, and not by the agent
        self.project = workspace / "pipeline"
        self.patched = workspace / "patched.duckdb"
        workspace.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", str(pipeline), str(self.project)], check=True)
        self.base_commit = _git(self.project, "rev-parse", "HEAD").strip()
        self.queries: dict[str, dict] = {}
        self.proposal: Proposal | None = None
        self._tested: str | None = None  # the diff that was last built

    # --- looking at data ---

    def list_tables(self) -> str:
        """List every table with its row count. Layers: bronze is raw data as received, silver is cleaned, gold is reported.
        published.fct_ed_daily is the gold table as it was last published before the incident."""
        out = query(self.original, "SELECT schema_name AS s, table_name AS t, estimated_size AS n FROM duckdb_tables() "
                                   "WHERE database_name = 'wh' ORDER BY ALL")  # fmt: skip
        return "\n".join(f"{s}.{t} ({n} rows)" for s, t, n in out.rows)

    def describe_table(self, table: str) -> str:
        """Show a table's columns and types, and three example rows. Use the full name, such as silver.int_encounters."""
        if not re.fullmatch(r"\w+\.\w+", table):
            raise ToolError("use the full name, such as gold.fct_ed_daily")
        cols = self._query(self.original, f"SELECT column_name, column_type FROM (DESCRIBE {table})")
        rows = self._query(self.original, f"SELECT * FROM {table} LIMIT 3")
        return "\n".join(f"{c}: {t}" for c, t in cols.rows) + "\n\nExamples:\n" + rows.as_text()

    def run_sql(self, sql: str, database: str = "original") -> str:
        """Run one SELECT (DuckDB SQL). Returns up to 40 rows and a query ID such as q3, which you can cite as evidence.
        database is "original" (the data as it is now) or "patched" (the result of your last test_patch)."""
        if database not in ("original", "patched"):
            raise ToolError('database must be "original" or "patched"')
        if database == "patched" and not self.patched.exists():
            raise ToolError("there is no patched database yet; call test_patch first")
        result = self._query(self.original if database == "original" else self.patched, sql)
        note = ""
        if database == "original":  # only the original can be replayed by someone else
            qid = f"q{len(self.queries) + 1}"
            self.queries[qid] = {"query_id": qid, "sql": sql, "result_digest": result.digest}
            note = f"[{qid}]\n"
        return note + result.as_text()

    def compare_periods(self, table: str, column: str, date_column: str, split_date: str, facility_code: str) -> str:
        """Compare one column's values before and after a date, for one hospital. For each value: its share of rows and
        rows per day in each period. Example: table=silver.int_encounters, column=disposition_code,
        date_column=service_date, split_date=2026-04-20, facility_code=RVG."""
        if not re.fullmatch(r"\w+\.\w+", table) or not all(re.fullmatch(r"\w+", c) for c in (column, date_column)):
            raise ToolError("table must look like schema.table, and columns must be plain names")
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", split_date) or not re.fullmatch(r"\w+", facility_code):
            raise ToolError("split_date must be YYYY-MM-DD and facility_code a plain code")
        sql = f"""
            WITH t AS (SELECT {column} AS v, {date_column}::DATE AS d, {date_column}::DATE >= DATE '{split_date}' AS after
                       FROM {table} WHERE facility_code = '{facility_code}'),
                 n AS (SELECT count(*) FILTER (NOT after) AS b, count(*) FILTER (after) AS a,
                              count(DISTINCT d) FILTER (NOT after) AS bd, count(DISTINCT d) FILTER (after) AS ad FROM t)
            SELECT v AS value,
                   round(count(*) FILTER (NOT after) / nullif(any_value(b), 0), 3) AS share_before,
                   round(count(*) FILTER (after) / nullif(any_value(a), 0), 3) AS share_after,
                   round(count(*) FILTER (NOT after) / nullif(any_value(bd), 0), 1) AS per_day_before,
                   round(count(*) FILTER (after) / nullif(any_value(ad), 0), 1) AS per_day_after
            FROM t, n GROUP BY v ORDER BY count(*) DESC, v LIMIT 30"""
        return self.run_sql(sql)

    def _query(self, warehouse: Path, sql: str):
        try:
            return query(warehouse, sql)
        except SqlRejected as e:
            raise ToolError(str(e)) from None

    # --- looking at code ---

    def list_files(self) -> str:
        """List the files of the dbt project, with the tables each model reads from (its upstream lineage)."""
        lines = []
        for name in _git(self.project, "ls-files").splitlines():
            line = name
            if name.startswith("models/") and name.endswith(".sql"):
                text = (self.project / name).read_text()
                refs = re.findall(r"ref\('(\w+)'\)", text)
                refs += [".".join(s) for s in re.findall(r"source\('(\w+)',\s*'(\w+)'\)", text)]
                line += f"  <- {', '.join(dict.fromkeys(refs))}"
            lines.append(line)
        return "\n".join(lines)

    def read_file(self, path: str) -> str:
        """Read one file of the dbt project, including your own edits."""
        return self._path(path, must_exist=True).read_text()[:MAX_FILE]

    def code_history(self, path: str = "") -> str:
        """Show recent commits with their dates and full changes, newest first. Give a path to see one file's history."""
        args = ["log", "-8", "--date=short", "--format=--- %h %ad %s", "-p", "--unified=2"]
        if path:
            args += ["--", str(self._path(path).relative_to(self.project.resolve()))]
        text = _git(self.project, *args)
        # The first commit adds every file; its message is enough.
        first = _git(self.project, "rev-list", "--max-parents=0", "--abbrev-commit", "HEAD").strip()[:7]
        head, _, tail = text.partition(f"--- {first}")
        out = head + (f"--- {first}{tail.splitlines()[0]}  (initial version, changes not shown)" if tail else "")
        return out[:MAX_FILE] or "no commits"

    def _path(self, path: str, must_exist: bool = False) -> Path:
        root = self.project.resolve()
        full = (root / path).resolve()
        if not full.is_relative_to(root) or ".git" in full.relative_to(root).parts:
            raise ToolError("that path is outside the project")
        if must_exist and not full.is_file():
            raise ToolError(f"no such file: {path}. Call list_files to see what exists.")
        return full

    # --- changing code, in a private copy ---

    def edit_file(self, path: str, old_text: str, new_text: str) -> str:
        """Change a file in your private copy: replace old_text, which must appear exactly once, with new_text.
        To add lines, repeat a nearby line in both. Nothing is final until you call submit."""
        full = self._path(path, must_exist=True)
        text = full.read_text()
        n = text.count(old_text) if old_text else 0
        if n != 1:
            raise ToolError(f"old_text appears {n} times in {path}; it must appear exactly once")
        full.write_text(text.replace(old_text, new_text))
        return f"changed {path}. Your changes so far:\n{self.diff()}"

    def undo_edits(self) -> str:
        """Throw away all your edits and start again from the current version of the project."""
        _git(self.project, "checkout", "-q", "--", ".")
        return "all edits undone"

    def diff(self) -> str:
        return _git(self.project, "diff", "--no-color", "--no-ext-diff")

    def test_patch(self) -> str:
        """Build the project with your edits on a private copy of the data and run its dbt tests. Shows which gold values
        changed. Afterwards, run_sql with database="patched" reads the result."""
        if not (diff := self.diff()):
            raise ToolError("you have not edited anything yet")
        candidate = self.patched.with_suffix(".tmp")
        shutil.copyfile(self.original, candidate)
        result = run_dbt(self.project, candidate)
        if not result.built:
            candidate.unlink()
            # A failed test on an early table also makes dbt skip everything after it.
            return f"BUILD FAILED. Failed or skipped: {', '.join(result.failures)}\n{result.log[-2500:]}"
        candidate.replace(self.patched)
        self._tested = diff
        status = "Build succeeded. All dbt tests pass." if result.ok else f"Tests failed: {', '.join(result.failures)}"
        return f"{status}\n\nGold values that changed:\n{self._gold_changes()}"

    def _gold_changes(self) -> str:
        columns = [
            c for (c,) in self._query(self.original, "SELECT column_name FROM (DESCRIBE gold.fct_ed_daily)").rows
        ]
        old, new = (
            {r[:2]: r[2:] for r in self._all_gold(db, columns)} for db in (self.original, self.patched)
        )  # fmt: skip
        lines = []
        for i, metric in enumerate(columns[2:]):
            for fac in sorted({k[0] for k in old | new}):
                days = sorted(d for f, d in old | new if f == fac and _differs(old.get((f, d)), new.get((f, d)), i))
                if days:
                    a, b = (_mean([t[fac, d][i] for d in days if (fac, d) in t]) for t in (old, new))
                    lines.append(f"{fac} {metric}: {len(days)} days, {days[0]} to {days[-1]}, average {a} -> {b}")
        return "\n".join(lines) or "none"

    def _all_gold(self, warehouse: Path, columns: list[str]) -> list[tuple]:
        import duckdb

        con = duckdb.connect(str(warehouse), read_only=True)
        try:
            return con.execute(f"SELECT {', '.join(columns)} FROM gold.fct_ed_daily").fetchall()
        except duckdb.Error as e:
            raise ToolError(f"gold.fct_ed_daily no longer has the expected columns: {e}") from None
        finally:
            con.close()

    # --- finishing ---

    def submit(self, outcome: str, root_cause: str, explanation: str, evidence: list[str]) -> str:
        """Finish the investigation. outcome is one of:
        "patch": your edits repair the numbers (they must have been built with test_patch);
        "escalate": the numbers are wrong but the data needed to repair them is missing, so people must act;
        "no_fault": the numbers are right and something real changed.
        root_cause: the one table, model or seed where the problem first enters, such as dim_facility, or "none".
        evidence: IDs of the queries that support this, such as ["q2", "q5"]."""
        if outcome not in OUTCOMES:
            raise ToolError(f"outcome must be one of {', '.join(OUTCOMES)}")
        if self.proposal:
            raise ToolError("already submitted")
        if unknown := [q for q in evidence if q not in self.queries]:
            raise ToolError(f"unknown query IDs: {unknown}. Known: {list(self.queries)}")
        if not evidence:
            raise ToolError("cite at least one query as evidence")
        if not explanation.strip():
            raise ToolError("explain what happened")
        diff = self.diff()
        if outcome == "patch" and not diff:
            raise ToolError("there are no edits to submit")
        if outcome == "patch" and diff != self._tested:
            raise ToolError("your current edits have not been built; call test_patch first")
        self.proposal = Proposal(
            incident_id=self.incident.id, outcome=outcome, root_cause=root_cause.strip() or "none",
            explanation=explanation, evidence=[self.queries[q] for q in dict.fromkeys(evidence)],
            patch=diff if outcome == "patch" else "", base_commit=self.base_commit,
        )  # fmt: skip
        self.output.write_text(json.dumps(self.proposal.to_dict(), indent=2) + "\n")
        return "submitted"


def _differs(a, b, i) -> bool:
    if a is None or b is None or (a[i] is None) != (b[i] is None):
        return True
    return a[i] is not None and abs(a[i] - b[i]) > 1e-6 * max(1, abs(a[i]))


def _mean(values) -> str:
    known = [float(v) for v in values if v is not None]
    return f"{sum(known) / len(known):.4g}" if known else "missing"
