"""Move tables between the lake and a local warehouse file (ADR 0001)."""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from pathlib import Path

import duckdb

from ..warehouse import STORAGE_VERSION
from .nessie import Nessie


@dataclass(frozen=True)
class S3:
    endpoint: str = "127.0.0.1:8333"
    key: str = ""
    secret: str = ""

    @classmethod
    def from_env(cls) -> S3:
        # The defaults are the throwaway credentials in infra/.env.example.
        return cls(os.environ.get("S3_ENDPOINT", "127.0.0.1:8333"), os.environ.get("S3_RUNNER_KEY", "runner-dev"),
                   os.environ.get("S3_RUNNER_SECRET", "runner-dev-secret"))  # fmt: skip


def connect(nessie: Nessie, branch: str, s3: S3 | None = None, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    s3 = s3 or S3.from_env()
    con = duckdb.connect()
    con.execute("INSTALL iceberg; LOAD iceberg; INSTALL httpfs; LOAD httpfs;")
    con.execute("SET iceberg_use_metadata_log = false")  # Nessie writes no metadata log; a branch has one writer
    con.execute(f"""CREATE SECRET lake (TYPE s3, KEY_ID '{s3.key}', SECRET '{s3.secret}', REGION 'us-east-1',
                    ENDPOINT '{s3.endpoint}', URL_STYLE 'path', USE_SSL false)""")
    con.execute(f"""ATTACH '' AS lake (TYPE iceberg, ENDPOINT '{nessie.base_url}/iceberg/{branch}',
                    AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none'{", READ_ONLY" if read_only else ""})""")
    return con


def _tables(con, database: str, schemas: tuple[str, ...]) -> list[tuple[str, str]]:
    return con.execute(
        "SELECT schema_name, table_name FROM duckdb_tables() WHERE database_name = ? AND schema_name IN ? ORDER BY ALL",
        [database, list(schemas)],
    ).fetchall()


def snapshot(nessie: Nessie, branch: str, warehouse: Path, schemas: tuple[str, ...] = ("bronze",)) -> str:
    """Copy `schemas` from a branch into a new warehouse file. Returns the commit that was read."""
    at = nessie.head(branch)
    con = connect(nessie, branch, read_only=True)
    con.execute(f"ATTACH '{warehouse}' AS wh (STORAGE_VERSION '{STORAGE_VERSION}')")
    for schema in schemas:
        con.execute(f"CREATE SCHEMA IF NOT EXISTS wh.{schema}")
        for (table,) in con.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_catalog = 'lake' AND table_schema = ?",
            [schema],
        ).fetchall():
            con.execute(f"CREATE TABLE wh.{schema}.{table} AS SELECT * FROM lake.{schema}.{table}")
    con.close()
    if nessie.head(branch) != at:
        raise RuntimeError(f"{branch} changed while it was being read")
    return at


def publish(nessie: Nessie, branch: str, warehouse: Path, schemas: tuple[str, ...] = ("silver", "gold")) -> str:
    """Write `schemas` from a warehouse file to a branch as one commit. Returns the new head.

    Tables go to a temporary branch first, so readers see all of the new tables or none of them.
    """
    base = nessie.head(branch)
    temp = f"{branch}-pub-{uuid.uuid4().hex[:8]}"
    nessie.create(temp, source=branch)
    try:
        con = connect(nessie, temp)
        con.execute(f"ATTACH '{warehouse}' AS wh (READ_ONLY)")
        for schema, table in _tables(con, "wh", schemas):
            con.execute(f"CREATE SCHEMA IF NOT EXISTS lake.{schema}")
            con.execute(f"DROP TABLE IF EXISTS lake.{schema}.{table}")
            con.execute(f"CREATE TABLE lake.{schema}.{table} AS SELECT * FROM wh.{schema}.{table}")
        con.close()
        return nessie.merge(temp, into=branch, verified_base=base)
    finally:
        nessie.delete(temp)


def differences(a: Path, b: Path) -> list[str]:
    """Names of the tables that do not hold exactly the same rows in two warehouse files."""
    con = duckdb.connect()
    con.execute(f"ATTACH '{a}' AS a (READ_ONLY)")
    con.execute(f"ATTACH '{b}' AS b (READ_ONLY)")
    listing = "SELECT schema_name, table_name FROM duckdb_tables() WHERE database_name = ? ORDER BY ALL"
    left, right = (con.execute(listing, [db]).fetchall() for db in ("a", "b"))
    found = [f"{s}.{t}" for s, t in set(left) ^ set(right)]
    for schema, table in set(left) & set(right):
        x, y = f"a.{schema}.{table}", f"b.{schema}.{table}"
        n = con.execute(
            f"SELECT count(*) FROM ((FROM {x} EXCEPT ALL FROM {y}) UNION ALL (FROM {y} EXCEPT ALL FROM {x}))"
        ).fetchone()[0]
        if n:
            found.append(f"{schema}.{table}")
    con.close()
    return sorted(found)
