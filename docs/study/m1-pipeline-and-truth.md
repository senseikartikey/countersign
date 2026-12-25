# M1: the pipeline, and how we know the truth

## What it does
A seeded simulator invents three emergency departments. dbt turns their events into one daily table. A **scenario** is built twice
from one seed: once with a fault, once without (the **clean twin**). A repair is correct only if its gold table equals the twin's.

```
simulate(seed) ─┬─► twin.duckdb ─────────────► dbt ─► the right answer      (answer/, never shown)
                └─► inject fault ─► bronze ──► dbt ─► green run, wrong gold (visible/)
```

## The five scenarios

| Scenario | What happened | Why dbt tests stay green | Right outcome |
|---|---|---|---|
| `acuity_codes_reversed` | One hospital flips codes 1-5 | Every code is still a valid code | Patch |
| `timezone_hardcoded` | A tidy-up commit reads all times as New York | About 1% of visits move one day; nothing is null or negative | Patch |
| `payer_versions_overlap` | New Medicaid version, old one never closed | Version IDs are unique; the double count happens in the join | Patch |
| `payer_missing` | One hospital stops sending payer for a third of visits | "Unknown" was always a legal group | Escalate |
| `patient_surge` | More patients | Nothing is wrong | No fault |

## Choices worth defending
- **The dbt tests are good on purpose.** Beating a weak test suite would prove nothing.
- **The first day of the feed is not reported.** The time zone fault first pushed visits to a day before the simulation began, and a dbt
  test caught that lone day. Real feeds have no such edge, so gold skips the partial first day. This made one fault silent that
  was not silent before, so it is written down here.
- **An innocent commit lands two days before every fault,** so blaming the last commit does not work.
- **The grader allows a relative difference of 1e-6** and checks for duplicate keys before joining, because a join can hide them.
- **`tests/test_boundaries.py` fails the build** if anything outside `bench/` imports the answer key.

## Questions to expect
**Why not use a real dataset?** With real data nobody knows the right answer. Here the twin is the right answer, to the last decimal.

**Doesn't synthetic data make it too easy?** It limits what can be claimed: the results are about these fault types, not all faults.
Four fault types are held out until the end to test how far it generalises.

**Why DuckDB and not Spark?** 38,000 events. A distributed engine would add failure modes and teach nothing about the question.

**What is a slowly changing dimension?** A reference table that keeps old versions with validity dates. Join on the code alone, or let
two versions overlap, and each fact row matches twice. That is scenario 3.

**What does this not test?** One gold table, one fault at a time, and faults I invented.
