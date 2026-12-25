# Architecture

Countersign repairs data errors that no test notices: the pipeline is green and the report is wrong. An AI agent proposes a repair. A verifier without
any AI has to prove it. A person signs. Only then does it reach `main`.

![Map of the system](diagrams/system.svg)

More drawings: [the life of an incident](diagrams/incident.svg), [the merge](diagrams/merge.svg), [how events reach the report](diagrams/events.svg),
[one incident, measured](diagrams/trace.svg) and [the database](diagrams/records.svg). Their sources are in `console/diagrams`, drawn with
[Archify](https://archify.si) (Apache-2.0) by `console/diagrams/build.mjs`.

## Four rules
1. **Whoever proposes never approves.** Agent, verifier and approver are separate, and the database refuses self-approval.
2. **What is merged is exactly what was verified.** An approval belongs to a hash of the patch, both base commits, both results and the verifier's version.
3. **The verifier never sees the answer key.** Only the benchmark's grader does, and it grades the verifier too. A test fails if other code imports it.
4. **"I don't know" is a good answer** when the data cannot be repaired.

## Parts
| Part | Where | Does | Read more |
|---|---|---|---|
| Simulator | `src/countersign/simulator` | Three invented emergency departments, the same data for the same seed | `study/m1` |
| Ingest | `ingest/` | Kafka to the lake, contract checks, dead letters | `study/m6`, ADR 0003 |
| Pipeline | `pipeline/`, `runner/` | dbt project, built in a container with no network | `study/m1`, ADR 0001 |
| Lake | `src/countersign/lake` | Iceberg tables with branches (Nessie, SeaweedFS) | ADR 0001, 0002 |
| Detector | `src/countersign/detector` | Compares the report with the hospitals' own totals and with its own past | `study/m2` |
| Agent | `src/countersign/agent`, `toolserver` | One loop, one model, tools over MCP | `study/m2` |
| Verifier | `src/countersign/verifier` | Ten checks on its own rebuild | `study/m3` |
| Control plane | `control-plane/` | Workflow, approvals, merge, audit log | `study/m4` |
| Console and site | `console/` | Where a person decides; also a static public site | `study/m5` |
| Benchmark | `src/countersign/bench` | Faults, clean twins, grading, crash tests | `BENCHMARK.md` |

## Choices, and what they cost
| Choice | Because | Cost |
|---|---|---|
| dbt runs offline on a copy | A patch is untrusted code: nothing to reach, nothing to steal | Copies all input every run; wrong for very large tables |
| A saga for the merge | Git and the lake share no transaction | For a moment, code is new and data is old |
| We compare base commits ourselves | Nessie accepts a merge when `main` moved on another table | Every writer has to take one lock |
| Events land on a branch | Otherwise each batch voids the open approval | New events wait for the next run |
| Java decides, Python works | The workflow needs a mature engine; the data tools live in Python | Two languages, joined by JSON schemas |
| A local model | Costs nothing, and a weak model is the harder test of the idea | Slow, and often wrong |

## What happens when something dies
| What | Then |
|---|---|
| Agent or verifier | Temporal notices within a minute and starts the step again |
| Control plane, at any point of a merge | It continues. 19 crash tests end in one merge or none (`make chaos`) |
| Ingest, between writing and telling Kafka | Events are written twice; the pipeline keeps the first copy (`make stream`) |
| A pipeline run | `main` has not moved, Postgres frees the lock, the next run cleans up (`make stream`) |
| The lake | Ingest waits and warns; workflows retry |

## Running it
`make up`, `make runner`, `make control`, then `make start`, and `make demo` in a second terminal. `make up-full` and `FULL=1 make start` add Kafka and tracing.
