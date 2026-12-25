# ADR 0002: we check the base commit ourselves before merging

**Status:** accepted, 2026-12-25 (measured in `spikes/m0/stale_merge.py`)

## Context
Rule 2 says we merge exactly what was verified. Nessie's merge call takes an expected hash for the target branch, which
looks like it would refuse if `main` had moved.

It does not. Nessie uses that hash to find **conflicting tables**. When `main` moved on an unrelated table, the merge was
accepted. When the same table had changed, it was refused (409).

That is reasonable for a catalog and wrong for us: a fix verified against one state of `main` could land on another.

## Decision
The control plane holds the pipeline lock, reads `main`'s hash, and compares it with the hash in the approval. If they differ,
the approval is void and verification runs again. Nessie's conflict check stays as a second line of defence.

## Consequence
The lock only works if every writer to `main` takes it. Only the control plane may hold credentials that can write to `main`.
