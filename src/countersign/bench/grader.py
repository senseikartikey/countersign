"""Score an outcome against the answer key. BENCHMARK ONLY."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import duckdb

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
