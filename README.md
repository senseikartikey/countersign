# Countersign

**An AI agent repairs data errors that no test notices. It is not allowed to approve its own work.**

**[Open the site](https://countersign-lac-phi.vercel.app)**: read eleven recorded cases, sign them, and then see what was really wrong.

The pipeline is green, and the report is wrong: a hospital reversed its urgency codes, or a payer list has a duplicate row. An agent finds the cause and
writes a patch. A verifier that contains no AI rebuilds it from nothing and tries to prove it wrong. A person signs. Only then does it reach `main`.

The question behind it: **does an independent check make an unreliable agent safe enough to use, and by how much?**

## What came out
A library of right and wrong repairs, the same ones through three gates:

| Gate | Wrong repairs accepted | Right repairs accepted |
|---|---|---|
| Trust the agent | 768 of 768 | 80 of 80 |
| The pipeline's own dbt tests | 626 of 768 | 80 of 80 |
| **The verifier** | **0 of 768** | 80 of 80 |

Then four kinds of error it had never seen, written after its code was frozen, run once:

| Gate | Wrong repairs accepted | Right answers accepted |
|---|---|---|
| The pipeline's own dbt tests | 156 of 207 | 17 of 17 |
| **The verifier** | **1 of 207** | **4 of 17** |

**It stayed safe and stopped being useful.** It refused all 13 right patches, because it takes what a hospital sends as the truth, and in these cases the hospital was
wrong. I left it that way: changing it now would only show that I can fit a test. Intervals, method and limits are in [BENCHMARK.md](docs/BENCHMARK.md).

A real model on a laptop (gpt-oss:20b) was right in 39 of 96 scored runs. It also sent 38 wrong answers, and **the verifier called none of them proven**: it
refused 15 and passed 23 to a person, marked as not proven. All 11 wrong patches among them had passed every dbt test.

## How it works
![Map of the system: the agent proposes, the verifier proves, a person decides, and only the control plane merges](docs/diagrams/system.svg)

- **An approval belongs to one exact result.** If the code or the data moves, it is void.
- **Code is in git and data is in Iceberg,** with no shared transaction. 19 crash tests kill the services around every merge step: always one merge or none.
- **Events arrive over Kafka** and may come twice, shuffled, broken or during an outage. The report comes out the same.
- **One incident is one trace,** across Java and Python, from the wrong number to the merge.

Java 25, Spring Boot, Temporal, Kafka, Postgres · Python, dbt, DuckDB, MCP, Ollama · Iceberg, Nessie, SeaweedFS · Next.js · OpenTelemetry, Grafana

## Try it
You need Docker, [uv](https://docs.astral.sh/uv/), Java 25, Maven and Node 24. No key and no paid service. A real agent run needs [Ollama](https://ollama.com) and
`gpt-oss:20b`; the demo can also run from a script, without any model.

```sh
make setup up runner control
AGENT_MODEL=script:$HOME/.cache/countersign/demo/script.json make start    # leave out AGENT_MODEL to use the model
make demo                                                                  # in a second terminal: break the pipeline
```
Open http://localhost:3100/console and sign in as `approver` / `approver-dev`.

| | |
|---|---|
| `make test` | unit and integration tests |
| `make gates` | the first table above |
| `make chaos` | kill services around every merge step |
| `make stream` | send events badly (after `make up-full`) |

## Read more
[Architecture](docs/ARCHITECTURE.md) · [Threat model, and what is not protected](docs/THREAT_MODEL.md) · [Benchmark](docs/BENCHMARK.md) ·
[Decisions](docs/adr) · [Engineering log, mistakes included](ENGINEERING_LOG.md)

The hospitals are invented and all data is simulated.

[MIT licence](LICENSE). The pages in `console/public/diagrams` contain the viewer of [Archify](https://github.com/tt-a1i/archify) (Apache-2.0), with its notices inside.
