# M0: proving the risky parts first

## What it does
Before building anything, four throwaway tests in `spikes/m0/` answered: do these tools really work together? Two answers were "no",
and both changed the design.

| Question | Answer |
|---|---|
| Can each incident have its own copy of the data? | Yes. A Nessie branch is a pointer, so creating one copies nothing |
| Can dbt write straight to a branch? | **No.** dbt bundles an older DuckDB that ignores the branch in the catalog address |
| Does Nessie refuse a merge when `main` has moved? | **Only if the same table changed.** A change to another table goes through |
| Can a Java workflow survive its Python worker being killed? | Yes. Temporal ran the step again on the new worker |

## Choices worth defending
- **dbt runs offline (ADR 0001).** Bronze is copied to a local file, dbt runs in a container with no network, and we publish the result.
  This began as a workaround and became the best security property here: code written by a model runs with nothing to reach and nothing to steal.
- **We compare the base commit ourselves (ADR 0002).** The verifier approved a result for one exact state of the data. Any change to `main`
  voids that, even in another table, because a join could now give a different answer.
- **A publish is one commit.** Tables are written to a temporary branch and merged, so a reader never sees half of them.

## Questions to expect
**What is Iceberg?** A table format. Data files plus metadata listing which files make up the table now. Changing a table means writing new
metadata and swapping one pointer, which gives atomic commits and time travel on plain object storage.

**What does Nessie add?** Iceberg versions one table. Nessie versions the whole catalog, so many tables can be branched and merged together.

**Your base check is "check, then act". Isn't that a race?** Yes. Between reading the head and merging, someone else could commit. The control
plane therefore takes a lock per pipeline first, and it is the only service that may write to `main`.

**Why Temporal and not a queue?** An incident waits hours for a person and spans two languages. A queue would leave me to write timers,
retries, and "where was I?" after a crash. Temporal stores each step's result and replays the workflow to where it stopped.
