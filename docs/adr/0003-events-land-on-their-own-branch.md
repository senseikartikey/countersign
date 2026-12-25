# ADR 0003: events land on their own branch, and only a pipeline run brings them to main

**Status:** accepted, 2026-12-25

## Context
The first version of the ingest service added events straight to `main`. All of its tests passed. It still broke the merge, for a reason found while
writing the threat model:
- An approval is tied to a commit of `main` (ADR 0002). Every batch of events makes a new commit, so every batch voided the approval that a person was
  about to give. After three rounds the incident would fail.
- If a batch landed between a merge and its reconciliation, `main` no longer equalled what was verified. The undo refuses to touch commits
  that are not ours, so it would have retried forever, holding the lock.

ADR 0002 already said it: the lock only works if every writer to `main` takes it. This was a new writer that did not.

## Decision
- The ingest service writes to the branch `landing`. It never writes to `main`.
- A pipeline run takes the lock, makes a branch from `main`, merges `landing` into it, builds and tests, and merges the result into `main` as one
  commit: the new events together with the report made from them.
- The run holds the lock as a row it never commits. If the run dies, Postgres takes the row back. An incident commits its row, because an incident
  has to continue after a crash and Temporal makes sure that it does.

This pattern is known as write-audit-publish.

## Consequences
- `main` moves only when a pipeline run or an approved repair moves it. A pipeline run still voids an open approval. That is right: the numbers
  the person was looking at have changed.
- Readers never see events that the report does not contain yet.
- While a run builds, no repair can merge. Runs take seconds here. Where they take hours, the lock should cover only the last step, with the base
  check repeated under it.
- Nothing stops a process that holds the storage key from ignoring all this. See the threat model.
