# M2: the agent

## What it does
A detector notices a symptom and opens an incident. One agent, in one loop, investigates with eleven tools and submits one of three
outcomes: `patch`, `escalate` or `no_fault`.

```
incident ─► loop: model ─► tool call ─► result ─┐
             ▲                                  │        agent process: no credentials, no files, one connection
             └──────────────────────────────────┘
                        │ MCP over stdin/stdout
             tool server: private copy of code and data, read-only SQL, sandboxed dbt
```

## Choices worth defending
- **One agent and a plain loop.** The benchmark has to run the same way on every model, and a framework would add behaviour I could not explain.
- **The tool server writes the proposal, not the agent.** It records the queries that really ran, so evidence is hard to invent.
- **SQL is locked in layers.** One statement, `SELECT` only, then DuckDB itself with external access off and its configuration locked.
  The parser is for good error messages. The lock is the defence.
- **Errors are returned as text,** so the model can correct itself.
- **Budgets on steps, tokens and time.** Running out is its own result. A crashed model server is never scored as a wrong answer.
- **The benchmark is tested first.** An "oracle" that knows the answer must score 100% *through the same tools*. A silent agent must score 0%.

## Mistakes found by reading transcripts, not scores
1. `describe_table` failed on every call. The first model wasted its steps on it. No test had used the tool normally.
2. The alert text gave totals for the mismatching days only. The model took them for the whole period and blamed the hospital.
3. Scenario folders were named after the fault, and one SQL query could show the path. Found before any scored run.
4. A tool description used the answer to one scenario as its example.

Each of these would have looked like "the model is weak" in a results table.

## Questions to expect
**Why MCP, and not plain function calls?** It puts a process boundary between the model loop and everything with access. It also means any
MCP client can use the same tools. Inside one process, plain functions would be simpler.

**What about instructions hidden in the data?** Assume the model will believe them. It has no tool that can do damage, and its patch must pass
a verifier that never reads its explanation.

**How do you handle a full context window?** Older tool results are shortened. Otherwise Ollama silently drops the start, which holds the task.

**Why a local model?** Cost, and it makes the claim stronger: if the verifier makes a weak model safe, a better model only adds more accepted fixes.
