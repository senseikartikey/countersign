# Engineering log

Newest entry on top. One entry per meaningful unit of work, especially anything that broke.

## 2026-12-25: M0, the risky parts work, with two design changes
**Did**: Local stack (Postgres, SeaweedFS, Nessie, Temporal). Proved: a write to a data branch leaves `main` alone; a branch
merges and rolls back; a drop on a branch keeps the files `main` uses; dbt runs with no network; a Java workflow survives
its Python worker being killed mid-task and finishes on attempt 2.
**Issue 1**: dbt cannot write to a Nessie branch: its bundled DuckDB 1.5.4 ignores the catalog's `uri` override (404).
**Fix**: dbt no longer talks to the lake at all. See ADR 0001.
**Issue 2**: Nessie accepted a merge although `main` had moved on another table.
**Fix**: The base check is ours to enforce. See ADR 0002.
**Issue 3**: DuckDB `UPDATE` on a Nessie table fails unless `iceberg_use_metadata_log = false`.
**Lesson**: A parameter called "expected hash" is not a compare-and-swap until you have tried to break it.
