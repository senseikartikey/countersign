"""Opening warehouse files. Shared by every service."""

from __future__ import annotations

from pathlib import Path

import duckdb

# dbt bundles an older DuckDB than ours (ADR 0001), so files are written in a format it can read.
STORAGE_VERSION = "v1.5.0"


def open_warehouse(path: Path, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open a warehouse file with its schemas on the default path."""
    con = duckdb.connect()
    mode = "READ_ONLY" if read_only else f"STORAGE_VERSION '{STORAGE_VERSION}'"
    con.execute(f"ATTACH '{path}' AS wh ({mode})")
    con.execute("USE wh")
    return con
