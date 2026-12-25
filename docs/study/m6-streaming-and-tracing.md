# M6: events over Kafka, and one trace per incident

## What it does
```
hospitals ─► Kafka ed.events ─► ingest (Java) ─► branch "landing" ─► pipeline run ─► main: bronze, silver, gold in one commit
                                   │ breaks the contract
                                   └─► ed.events.dead, with the reason and where it came from
```
- `ingest/` reads events in batches, checks each against `contracts/ed_event.schema.json`, and adds the good ones to the Iceberg table. One batch is
  one commit.
- `python -m countersign.runner.refresh` is one pipeline run. It takes the same lock as a merge, and publishes only when every test passed.
- With `make up-full` and `FULL=1 make start`, every service reports to Grafana at http://localhost:3300 (dashboard "Countersign").
- `make stream` proves the promise below. It needs no AI.

## The promise: the way events travel cannot change the report
`make stream` sends the same 42,384 events four ways. Each time `main` must stand still until the pipeline runs, and then gold must equal a build that
never saw Kafka. At the end it kills a pipeline run halfway: `main` has not moved, the lock is free, and the next run cleans up.

| Case | What happens | Rows landed (one run) | Gold |
|---|---|---|---|
| once | In order | 42,384 | right |
| again | All of them a second time, shuffled, with 60 malformed messages | 84,768, and 60 refused | right |
| killed | The service dies after writing and before telling Kafka, then starts again | 56,213 | right |
| lake down | The catalog is stopped while events arrive | 42,384 | right |

## Choices worth defending
- **At least once, not exactly once.** Kafka's transactions cover Kafka. They do not cover a table in Iceberg. So the service writes first, tells Kafka
  second, and may write twice. The pipeline keeps the first copy of each `event_id`, which it must do anyway because hospitals re-send.
- **Events do not touch `main`.** They wait on a branch until a pipeline run takes them in. Otherwise every batch would void the approval a person is
  about to give (ADR 0003).
- **Two ways to hold one lock.** An incident commits its row, because it must survive a crash. A pipeline run does not commit, so a crash frees it.
- **Never skip on failure.** If the lake is down the service tries the same batch again, waiting up to 30 seconds between tries, for as long as it takes.
  A malformed message is different: trying again cannot help, so it goes to the dead-letter topic at once.
- **The refused message is kept exactly as it came.** The reason is in a header. Whoever fixes the source can send the original again.
- **Keyed by visit.** Events of one visit stay in order, and visits spread over three partitions.
- **The contract cannot catch what this project is about.** An acuity of 4 that should be 2 is well formed. A test in `ContractTest` says so.
- **The trace travels with the work.** The detector starts it, the HTTP header carries it to Java, Temporal's headers carry it to the Python workers, and
  the MCP library adds the tool calls. One incident gave 62 spans over four services, including the wait for the person.
- **The measured agent is the running agent.** Tracing wraps the model from outside, in the worker. The agent's code is unchanged.
- **The dashboard has its own database login,** which can read five tables and write nothing.

## What went wrong
- **The first version wrote events straight to `main`,** and all its tests passed. It would have voided every approval, and an unlucky batch could have
  frozen the pipeline with the lock held. Each part was right by itself. I found it by asking "who else writes here?" for the threat model.
- The kill test passed at first without testing anything: the kill never landed between the write and the acknowledgement, so no row was ever written
  twice. Now the test puts Kafka's position back to where it was, which is that exact moment, and requires the duplicates to be there.
- During an outage the service retried without logging a word. Now it warns and counts, and the test requires the warning.
- I first rebuilt the agent's steps from its transcript. They were 0.9 seconds early, because starting the tool server was not in the
  transcript. Real spans replaced them.

## Questions to expect
**Why Kafka for this volume?** The volume does not need it. It is here to show the failure handling, and the core claim does not depend on it.
The benchmark runs without it.

**Does bronze grow forever with duplicates?** Yes, until someone compacts it. Bronze records what arrived. A real system would set a retention period.

**What if the dead-letter write fails?** The batch is not acknowledged, so all of it is tried again: duplicates, never a loss.

**What is missing for production?** One Kafka broker, no authentication, no alerts on the dead-letter topic, a schema file instead of a registry, and
small files from small batches that nobody compacts. Traces keep every request; at volume they would be sampled.
