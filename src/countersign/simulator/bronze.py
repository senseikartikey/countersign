"""Write a simulated world into a DuckDB file as the bronze layer."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pyarrow as pa

from .world import World

# dbt bundles an older DuckDB than ours (ADR 0001), so files are written in a format it can read.
STORAGE_VERSION = "v1.5.0"

DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE bronze.raw_ed_events (
  event_id VARCHAR, facility_code VARCHAR, encounter_id VARCHAR, patient_key VARCHAR, event_type VARCHAR,
  event_ts_local TIMESTAMP, acuity_code VARCHAR, payer_code VARCHAR, disposition_code VARCHAR,
  batch_date DATE, received_at TIMESTAMP);
CREATE TABLE bronze.raw_facility (
  facility_code VARCHAR, facility_name VARCHAR, timezone VARCHAR, licensed_beds INTEGER);
CREATE TABLE bronze.raw_payer_ref (
  payer_code VARCHAR, payer_group VARCHAR, valid_from DATE, valid_to DATE, loaded_on DATE);
CREATE TABLE bronze.raw_source_changelog (facility_code VARCHAR, noted_on DATE, message VARCHAR);
CREATE TABLE bronze.raw_control_totals (
  facility_code VARCHAR, batch_date DATE, measure VARCHAR, code VARCHAR, total BIGINT);
"""

# What each hospital says it sent, counted at the source after removing its own re-sends.
CONTROL_TOTALS = """
CREATE OR REPLACE TABLE bronze.raw_control_totals AS
WITH sent AS (SELECT DISTINCT ON (event_id) * FROM bronze.raw_ed_events ORDER BY event_id, received_at)
SELECT facility_code, batch_date, 'events' AS measure, event_type AS code, count(*) AS total FROM sent GROUP BY ALL
UNION ALL
SELECT facility_code, batch_date, 'acuity', acuity_code, count(*) FROM sent WHERE event_type = 'TRIAGE' GROUP BY ALL
UNION ALL
SELECT facility_code, batch_date, 'payer', coalesce(payer_code, '(blank)'), count(*)
FROM sent WHERE event_type = 'ARRIVAL' GROUP BY ALL
ORDER BY ALL
"""


def open_warehouse(path: Path, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open a warehouse file with its schemas on the default path."""
    con = duckdb.connect()
    mode = "READ_ONLY" if read_only else f"STORAGE_VERSION '{STORAGE_VERSION}'"
    con.execute(f"ATTACH '{path}' AS wh ({mode})")
    con.execute("USE wh")
    return con


def _insert(con, table: str, rows: list[tuple]) -> None:
    if not rows:
        return
    names = [r[0] for r in con.execute(f"DESCRIBE bronze.{table}").fetchall()]
    batch = pa.table({n: list(col) for n, col in zip(names, zip(*rows, strict=True), strict=True)})
    con.register("batch", batch)
    con.execute(f"INSERT INTO bronze.{table} SELECT * FROM batch")
    con.unregister("batch")


def write_bronze(world: World, path: Path) -> None:
    con = open_warehouse(path)
    con.execute("BEGIN")
    con.execute(DDL)
    _insert(con, "raw_ed_events", world.events)
    _insert(con, "raw_facility", world.facilities)
    _insert(con, "raw_payer_ref", world.payers)
    _insert(con, "raw_source_changelog", world.changelog)
    con.execute(CONTROL_TOTALS)
    con.execute("COMMIT")
    con.close()
