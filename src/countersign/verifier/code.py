"""Checks that read the patch itself, before anything runs."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import sqlglot
from sqlglot import exp

from .check import Check

ALLOWED = re.compile(r"models/(silver|gold)/\w+\.sql|seeds/\w+\.csv")
# Evidence the verifier relies on. A pipeline that reads it could copy the expected answer into the report.
OFF_LIMITS = {"raw_control_totals", "raw_source_changelog"}
REF = re.compile(r"\{\{\s*ref\(\s*'(\w+)'\s*\)\s*\}\}")
SOURCE = re.compile(r"\{\{\s*source\(\s*'(\w+)'\s*,\s*'(\w+)'\s*\)\s*\}\}")


class Unreadable(ValueError):
    pass


def parse(sql: str) -> exp.Expression:
    """Parse a dbt model. Only plain ref() and source() are understood; other templating could hide anything."""
    plain = SOURCE.sub(r"__src.\2", REF.sub(r"__ref.\1", sql))
    if "{{" in plain or "{%" in plain or "{#" in plain:
        raise Unreadable("uses templating other than ref() and source()")
    try:
        trees = [t for t in sqlglot.parse(plain, dialect="duckdb") if t is not None]
    except sqlglot.errors.SqlglotError as e:
        raise Unreadable(f"cannot be parsed: {str(e)[:200]}") from None
    if len(trees) != 1 or not isinstance(trees[0], exp.Query):
        raise Unreadable("is not a single SELECT")
    return trees[0]


def changed_files(project: Path) -> list[str]:
    subprocess.run(["git", "add", "-AN"], cwd=project, check=True)  # so that new files show up as well
    out = subprocess.run(["git", "diff", "--name-only", "--no-renames", "HEAD"], cwd=project, check=True,
                         capture_output=True, text=True).stdout  # fmt: skip
    return out.splitlines()


def check_policy(project: Path, files: list[str]) -> Check:
    name = "policy"
    if bad := [f for f in files if not ALLOWED.fullmatch(f)]:
        return Check(name, "fail", f"changes files that a repair may not touch: {', '.join(bad)}")
    for f in files:
        path = project / f
        if not path.exists():
            return Check(name, "fail", f"deletes {f}")
        if path.is_symlink():
            return Check(name, "fail", f"{f} is a link")
        if f.endswith(".csv"):
            continue
        try:
            tree = parse(path.read_text())
        except Unreadable as e:
            return Check(name, "fail", f"{f} {e}")
        ctes = {c.alias_or_name for c in tree.find_all(exp.CTE)}
        for table in tree.find_all(exp.Table):
            if table.name in OFF_LIMITS:
                return Check(name, "fail", f"{f} reads {table.name}, which exists to check the pipeline")
            if table.db not in ("__ref", "__src") and table.name not in ctes:
                return Check(name, "fail", f"{f} reads {table.sql('duckdb')[:80]} without ref() or source()")
    return Check(name, "pass", f"changes only {', '.join(files)}")


def _filters(tree: exp.Expression) -> set[str]:
    kinds = (exp.Where, exp.Having, exp.Qualify, exp.Limit, exp.Distinct)
    return {node.sql("duckdb") for kind in kinds for node in tree.find_all(kind)}


def _constants(tree: exp.Expression) -> set[str]:
    """Values written by hand into the output: the results of a CASE, and defaults for blanks."""
    found = set()
    for node in tree.find_all(exp.Case):
        branches = [i.args.get("true") for i in node.args.get("ifs", [])] + [node.args.get("default")]
        found |= {node.sql("duckdb") for b in branches if isinstance(b, exp.Literal | exp.Neg)}
    for node in tree.find_all(exp.Coalesce):
        if any(isinstance(e, exp.Literal) for e in node.expressions):
            found.add(node.sql("duckdb"))
    return found


def check_masking(before: Path, after: Path, files: list[str]) -> Check:
    """Point the approver at new filters and hand-written values. Often right, but also how problems get hidden.

    This does not change the verdict. It used to, and in 20 benchmark scenarios it never caught a bad repair that the
    other checks missed, while it held back good ones.
    """
    notes = []
    for f in files:
        if not f.startswith("models/") or not f.endswith(".sql"):
            continue
        new = parse((after / f).read_text())
        old = parse((before / f).read_text()) if (before / f).exists() else None
        added = _filters(new) - (_filters(old) if old else set())
        notes += [f"{f} adds a filter: {x[:160]}" for x in sorted(added)]
        added = _constants(new) - (_constants(old) if old else set())
        notes += [f"{f} writes a fixed value: {x[:160]}" for x in sorted(added)]
    return (
        Check("masking", "note", "; ".join(notes))
        if notes
        else Check("masking", "pass", "no new filters or fixed values")
    )
