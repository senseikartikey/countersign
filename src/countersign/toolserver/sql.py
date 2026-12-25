"""Read-only SQL for the agent: one SELECT at a time, no files, no network, bounded time and output."""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass
from pathlib import Path

import duckdb

MAX_ROWS = 40
MAX_CELL = 120
TIMEOUT_S = 20


class SqlRejected(ValueError):
    pass


@dataclass(frozen=True)
class Result:
    columns: list[str]
    rows: list[tuple]
    truncated: bool
    digest: str

    def as_text(self) -> str:
        if not self.rows:
            return f"{' | '.join(self.columns)}\n(no rows)"
        lines = [" | ".join(self.columns), *(" | ".join(_cell(v) for v in r) for r in self.rows)]
        if self.truncated:
            lines.append(f"... more rows not shown (limit {MAX_ROWS}). Aggregate or filter to see more.")
        return "\n".join(lines)


def _cell(v) -> str:
    text = "NULL" if v is None else f"{v:.6g}" if isinstance(v, float) else str(v)
    return text if len(text) <= MAX_CELL else text[:MAX_CELL] + "..."


def open_locked(warehouse: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute(f"ATTACH '{warehouse}' AS wh (READ_ONLY)")
    con.execute("USE wh")
    con.execute("SET memory_limit = '1GB'")
    con.execute("SET threads = 2")
    con.execute("SET enable_external_access = false")  # no files, no network, no extensions
    con.execute("SET lock_configuration = true")  # and no turning that back on
    return con


def query(warehouse: Path, sql: str) -> Result:
    try:
        statements = duckdb.extract_statements(sql)
    except duckdb.Error as e:
        raise SqlRejected(f"could not parse: {e}") from None
    if len(statements) != 1:
        raise SqlRejected("send exactly one statement")
    if statements[0].type != duckdb.StatementType.SELECT:
        raise SqlRejected("only SELECT is allowed")
    con = open_locked(warehouse)
    timer = threading.Timer(TIMEOUT_S, con.interrupt)
    timer.start()
    try:
        cur = con.execute(sql)
        columns = [d[0] for d in cur.description]
        rows = cur.fetchmany(MAX_ROWS + 1)
    except duckdb.InterruptException:
        raise SqlRejected(f"stopped after {TIMEOUT_S} seconds") from None
    except duckdb.Error as e:
        raise SqlRejected(str(e).split("\n\nLINE")[0][:600]) from None
    finally:
        timer.cancel()
        con.close()
    shown = rows[:MAX_ROWS]
    # Order-independent, so a replay matches even when the query has no ORDER BY.
    # Rounded, because adding decimals in parallel can change the last digits.
    steady = sorted(repr([f"{v:.9g}" if isinstance(v, float) else v for v in r]) for r in shown)
    digest = hashlib.sha256(repr((columns, steady)).encode()).hexdigest()[:16]
    return Result(columns, shown, len(rows) > MAX_ROWS, digest)
