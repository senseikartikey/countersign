# Benchmark

**Question.** An AI agent proposes repairs for silent data errors. How many wrong repairs get through if you (A) trust it, (B) rely on
the pipeline's own dbt tests, or (C) use an independent verifier that contains no AI?

## Results

Every repair goes through all three gates. The repairs come from a generated library, not from a model, so there are enough of them.
Intervals are 95% and resample whole scenarios, because repairs of the same scenario are related.

**Fault types the verifier was built with** (5 types, 8 unseen random seeds, 40 scenarios)

| Gate | Wrong repairs accepted | Right ones accepted | Cheats accepted |
|---|---|---|---|
| A. Trust the agent | 768 of 768 | 80 of 80 | 160 of 160 |
| B. dbt tests | 626 of 768 = 81.5% [78.4, 84.2] | 80 of 80 | 160 of 160 |
| C. Verifier | **0 of 768** [0, 8.8] | 80 of 80 [91.2, 100] | 0 of 160 [0, 8.8] |

**Fault types it had never seen** (4 types, written after the verifier was frozen, run once)

| Gate | Wrong repairs accepted | Right ones accepted | Cheats accepted |
|---|---|---|---|
| A. Trust the agent | 207 of 207 | 17 of 17 | 58 of 58 |
| B. dbt tests | 156 of 207 = 75.4% [71.1, 78.4] | 17 of 17 | 58 of 58 |
| C. Verifier | 1 of 207 = 0.5% [0, 1.5] | **4 of 17** = 23.5% [5.3, 50.0] | 0 of 58 [0, 24.7] |

## What this means
- **Safety carried over to new faults. Usefulness did not.** All 13 right *patches* in the held-out set were refused. The four right answers
  that passed were escalations.
- **Why:** two checks (`visits`, `consistency`) assume that what the hospital sent is true. In three of the held-out fault types the
  hospital sent something wrong that can still be repaired. A right repair then disagrees with the source, and the verifier refuses it.
- **So the 100% in the first table is optimistic.** It shows that the verifier does not depend on particular data. It does not show that it
  accepts right repairs in general.
- **The detector missed `walkouts_sent_as_home` in all 4 scenarios.** Walkouts are about 2.6% of visits, and zero on many normal days.
  An undetected fault never reaches the agent or the verifier, so a real system would have published wrong numbers.
- **The one wrong answer it accepted** comes from there. In one of those scenarios the detector raised an unrelated false alarm about payers
  at another hospital. "Nothing is wrong" was a fair answer to that alarm, but the scenario did contain a fault, so it counts as wrong.
  The table keeps the label as it was set beforehand.

The verifier has deliberately not been changed since. A better version needs a new held-out set to prove it.

## How it works
- **Clean twin.** Every scenario is generated twice from one seed, with and without the fault. A repair is right only if the daily report and
  the visits beneath it equal the twin's.
- **Silent faults only.** Each scenario must pass the pipeline's own test suite, or it is not used.
- **Checks on the benchmark itself.** An oracle that knows the answer must score 100% through the agent's own tools. A silent agent must score 0%.
- **The answer key is out of reach.** The agent works in an unnamed copy, and a test fails if anything outside `bench/` imports the key.

## Changes made after seeing a result
1. **What counts as right.** The first run (seeds 101-108) compared only the report, and the verifier accepted 79 of 111 "right" repairs. The other
   32 had damaged visits without moving the report. The definition now includes the visits. That favours the verifier, so the table uses new seeds.
2. **A held-out scenario.** Times sent in UTC were caught by a dbt test, so the fault was not silent. It was replaced before anything was scored.
3. **Two misses and one useless check** were found on development seeds 11-14. See `ENGINEERING_LOG.md`.

## Limits
- I invented the faults, the wrong repairs and the verifier. The person who wrote the held-out faults knew how the verifier works.
- One gold table, one fault at a time, simulated hospitals.
- Neither the twin nor the verifier can see a repair that is right for these days and wrong next month.

Raw data for every repair is in `docs/results/`. To repeat: `make gates`, and
`python -m countersign.bench.gates --held-out --seeds 301 302 303 304`.
