# Engineering log

Newest entry on top. One entry per meaningful unit of work, especially anything that broke.

## 2026-12-26: The site becomes a room
**Did**: New design for every page. The home page follows one error through a 3D hospital data room, where each station lights up as the case reaches it.
The room is a three.js scene, path-traced on the GPU to pictures by `console/scene/render.mjs`. Graphs and Archify diagrams stay, in the new colours.
**Issue**: On a phone the menu and the room both stuck to the top of the screen, and the menu covered the room. **Fix**: On small screens only the room stays.
**Choice**: Pictures instead of live 3D. The page needs no 3D engine, and the light is better than a phone could compute.

## 2026-12-26: Published, and the first run on another machine
**Did**: Public repository, MIT licence, public site on Vercel.
**Issue 1**: The first CI run failed, and `make demo` would have failed for everyone but me. A new catalog has no commits, and Nessie cannot merge without a
common ancestor. My catalog had a history since the first day. **Fix**: The first publish moves the empty branch instead of merging, and a test starts from an
empty branch.
**Issue 2**: The site answered 404 on every page, then on the diagrams only. Vercel had not recognised the framework, and it drops `.html` from addresses.
**Fix**: Both are now written down in `console/vercel.json`.
**Issue 3**: One CI run failed after a change to a single README link. The crash tests kill the control plane right after its last step, and then did not always
notice that it was dead before the next case began. The system was right and its test had a race. **Fix**: Every case first makes sure the service is running.
**Lesson**: "Works from a clean checkout" is a claim like any other. It was untested until today.

## 2026-12-25: The full agent run, and a new face for the site
**Did**: 108 runs of gpt-oss:20b, unattended. Right in 39 of 96 scored runs; 38 wrong answers, none called proven, 23 of them passed to a person with a
warning. New design for the site and the console: a three-part form, a walk through one real case, six diagrams drawn with Archify.
**Issue 1**: "The verifier stopped all 38" was the tempting sentence, and it is false: it refused 15. **Fix**: The export now counts refused and warned
apart, and every page that shows the zero shows the 23 too.
**Issue 2**: The new blue band and the form labels had the same CSS class name, so the labels on the benchmark page turned blue. Found by looking at the page.
**Issue 3**: Signing on the home page drew no signature, because the component took "the third signer" to mean "the person". **Fix**: It looks at the role.
**Lesson**: Before writing down a perfect score, check what the other outcomes were.

## 2026-12-25: M6, events over Kafka and one trace per incident
**Did**: Ingest service (Spring, Kafka) with contract checks and a dead-letter topic, a pipeline run on `main`, OpenTelemetry through Java and
Python, a Grafana dashboard. Events sent twice, shuffled, broken, through a kill and through an outage all give the same gold.
One incident is one trace: 62 spans, four services.
**Issue 1**: Ingest wrote straight to `main`. Its tests passed, but every batch would have voided the open approval, and a batch in the wrong
moment could have frozen the pipeline with the lock held. Found while writing the threat model, not by a test.
**Fix**: Events land on their own branch, and only a pipeline run that holds the lock brings them to `main`. ADR 0003.
**Issue 2**: The kill test passed without producing one duplicate row, so it proved nothing.
**Fix**: It now recreates the moment between the write and the acknowledgement, and fails if there are no duplicates.
**Issue 3**: The service hid an outage: it retried for as long as needed and logged nothing. **Fix**: A warning, a counter, and a test that wants them.
**Issue 4**: My own check hung. It let go of the Kafka client before the answer came, and a broad `except` hid that.
**Lesson**: Two parts that are each right can be wrong together. And for a test that passes, ask what it would have looked like if the bad
thing had never happened.

## 2026-12-25: M5, the console and the public replay
**Did**: One Next.js codebase, two builds. The console lets a person read the evidence and approve or refuse. The public site is plain
files: recorded cases in which the visitor signs before seeing the truth, and every repair of the benchmark. Tested in a real browser:
sign in, wait for the verifier, approve, and gold on main equals the clean twin.
**Issue 1**: A symptom that came back after a merged repair was ignored, because it got the id of the closed incident.
**Fix**: After a merge the same symptom opens a new incident. Any other ending still counts as known.
**Issue 2**: Test incidents filled the queue. **Fix**: The store tests and the crash tests remove theirs when they pass.
**Model comparison** (8 development faults, one run each): gpt-oss:20b 3 right, qwen3.5:9b 1, gemma4:12b 0. The small ones mostly ran out
of steps. One run per fault is enough to pick a model, not to rank them.
**Lesson**: Clicking through the real thing found in five minutes what the API tests had not.

## 2026-12-25: M5, the held-out faults show what the verifier cannot do
**Did**: Froze the verifier (tag `frozen-before-held-out`), wrote four new fault types, ran them once.
**Result**: 1 of 207 wrong repairs accepted, 0 of 58 cheats, but also 0 of 13 right patches. Known fault types: 0 of 768 and 80 of 80.
**Cause**: Two checks treat what the hospital sent as the truth. When the hospital is wrong and the data can still be repaired, they refuse
the right repair.
**Not fixed**: The rule was to publish and not tune. A second version needs a new held-out set.
**Lesson**: A perfect score on faults I chose said little. And read the rows: one "detected" fault was really an unrelated false alarm.

## 2026-12-25: M4, a merge across two systems that survives being killed
**Did**: Java control plane (Spring Boot, Temporal, Postgres), Python workers, approval API, and 19 crash cases. Before and after every
merge step the process is halted with no clean-up. Each case ends with exactly one merge, or none, and a free lock.
**Issue 1**: The workflow believed the content of the approval signal. The agent's worker is a Temporal client too, so it could have
approved its own patch.
**Fix**: The signal carries nothing. The workflow reads the decision from Postgres, which the agent has no login for.
**Issue 2**: A crash between saving a decision and sending the signal would have lost it.
**Fix**: Repeating a decision is safe, and the workflow looks in the database once more at its deadline.
**Lesson**: Ask of every message "who else could send this?".

## 2026-12-25: M3, the verifier, and a definition I had to change
**Did**: Ten checks, a library of about 25 repairs per incident, and three gates over the same repairs.
**Issue 1**: `everyone_is_level_3` passed: the metric became blank, and blank looked healthy. `flip_1d_late` passed: one bad day is
shorter than the detector's minimum run.
**Fix**: The symptom check now looks at every day of the incident, and treats a vanished value as a failure.
**Issue 2**: On unseen seeds 101-108 the verifier refused 32 of 111 "right" repairs. They damaged individual visits without moving the report.
**Fix**: "Right" now means that the report and the visits equal the clean twin. This change favours the verifier, so the reported
numbers come from new seeds, 201-208.
**Lesson**: `masking` seemed obviously useful, caught nothing alone, and blocked good repairs. Measure each check.

## 2026-12-25: M2, tools and one loop
**Did**: Detector, eleven tools over MCP, the agent loop, budgets, and baselines that need no AI (oracle 5/5, silent 0/5).
**Issue**: The first local model run failed. The transcript showed why: `describe_table` was broken, and the alert's wording was misleading.
**Fix**: Both fixed, that run thrown away, and a test now uses every tool the normal way.
**Lesson**: Read transcripts before believing a score.

## 2026-12-25: M1, five silent faults and a way to know the truth
**Did**: Seeded simulator, dbt project with a sensible test suite, sandboxed runner, five scenarios, clean twin, grader, lake layer.
All five run green. Four have wrong gold, one (a real surge) is right. The three reference fixes match the twin exactly.
**Issue**: `timezone_hardcoded` was caught by a dbt test, through a stray day before the simulation starts.
**Fix**: Gold no longer reports the feed's partial first day. The test was not weakened. Recorded in `docs/study/m1-pipeline-and-truth.md`.
**Lesson**: When a benchmark case fails to be hard, find out whether the world is unrealistic before touching the checks.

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
