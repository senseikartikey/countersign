# M4: the control plane

## What it does
A Java service owns the life of an incident. Python workers do the investigating and the proving; Java decides what happens next, asks a
person, and is the only one that may change `main`.

```
DETECTED ─► INVESTIGATING ─► PROPOSED ─► VERIFYING ─► AWAITING_APPROVAL ─► MERGING ─► RECONCILING ─► CLOSED
                 ▲                           │                │                │            │
                 └──── refused, once ────────┘             EXPIRED             └────────────┴──► ROLLED_BACK
                                             ▲                │ main moved
                                             └────────────────┘
```

## The merge
Code lives in git and data lives in Nessie. No transaction covers both, so it is a **saga**: steps that can each be repeated, and an undo.

1. Take the lock for this pipeline (a row in Postgres).
2. Is code main still at the verified base? Is data main? If not, the approval is void: verify again, ask again.
3. Merge the code with `git update-ref main <new> <expected old>`, an atomic compare-and-swap.
4. Merge the data. The commit message carries the incident and the verified commit.
5. Compare main with what was verified. On any problem, undo both.

**What if it dies right after step 4, before anyone recorded that it worked?** The step runs again, finds its own label on top of the
expected base, and does nothing. This is the case to be able to explain at a whiteboard.

## Choices worth defending
- **An approval belongs to one verdict,** identified by a hash over the patch, both bases, both results and the verifier's version.
- **The verifier's own rebuild is what gets merged,** not the agent's, and not a third build afterwards.
- **The database has the last word.** A trigger refuses self-approval, and the app's role cannot update or delete audit events.
- **The approval signal is empty.** See the engineering log: a signal with content could have been forged by the agent's worker.

## Questions to expect
**Why not two-phase commit?** Git and Nessie have no prepare step. Even where one exists, 2PC blocks when the coordinator dies.

**Can readers see new code with old data?** Yes, for the moment between steps 3 and 4. The next pipeline run is the only consumer of the
code, and it would have to take the same lock.

**What if undo fails?** It retries without limit and keeps the lock, so nothing else can merge. If data main holds changes that are not
ours, it refuses to touch them: a stopped pipeline is better than deleting someone's work.

**Is anything not protected here?** The local Temporal and Nessie have no login. In production each worker would have its own identity: the
agent's could poll only its own queue, and only the control plane could write `main` in Nessie and in the storage bucket.

**Exactly-once?** No. Steps run at least once and are written so that repeating them changes nothing.
