# ADR 0001: dbt runs offline, and results are published in one commit

**Status:** accepted, 2026-12-25 (measured in `spikes/m0/`)

## Context
The plan was for dbt to write straight to an incident's Nessie branch. The spike found:
- dbt-oss 2.0.15 bundles DuckDB 1.5.4, whose Iceberg client ignores the `uri` override Nessie returns for a
  branch-scoped catalog. Every request after the first gets a 404. DuckDB 2.0.1 handles it correctly.
- DuckDB 2.0.1 cannot create several Iceberg tables in one atomic transaction, and has no `CREATE OR REPLACE` for Iceberg.

## Decision
The runner does three steps:
1. **Snapshot** the input tables at an exact Nessie commit into a local DuckDB file (storage version 1.5.0).
2. **Run dbt** on that file in a container with no network, a read-only filesystem, no capabilities and no credentials.
3. **Publish**: write the results to a temporary branch, then merge it into the incident branch as one commit.

## Why it is better than the plan
- A patch is untrusted code. Here it has nothing to reach and nothing to steal.
- Readers never see half of a publish.
- Input is pinned to a commit, so a run can be repeated exactly.

## Cost
Inputs are copied on every run. That is fine at this size and wrong for very large tables, where the
transformation should run next to the data and isolation has to come from the platform.
