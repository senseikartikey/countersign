# Threat model

**What is protected:** the published report and the code that makes it, both on `main`. A wrong change that looks right is worse than no change.

**Who is not trusted:** the model, anything the model writes, and any text inside the data. A hospital's feed can contain sentences, and a model may obey
them. The verifier, the control plane and the person who approves are trusted.

## Threats and what stops them
| Threat | What stops it | Where it is tested |
|---|---|---|
| The agent changes production data | It has eleven tools, all on a private copy. It gets no key, no shell, no network | `test_agent.py` |
| It breaks out through SQL | One `SELECT` at a time; DuckDB has external access off and its settings locked | `test_agent.py` |
| Its patch runs harmful code | Only models and seeds may change, `ref()` and `source()` are the only templating; dbt runs with no network, no privileges and a read-only system | `test_verifier.py` |
| Its patch hides the symptom | The verifier rebuilds it and compares with evidence the pipeline did not make | `BENCHMARK.md` |
| Its patch copies the expected answer into the report | A patch that reads the control totals or the change log is refused | `test_policy.py` |
| It invents evidence | The tool server records the queries that ran; the verifier runs them again | `test_verifier.py` |
| It learns to get past the verifier | It hears only the names of failed checks, and gets one more try | `IncidentWorkflowTest` |
| It approves its own patch | It has no login; the database refuses; the approval message is empty, the workflow reads the decision from the database | `IncidentStoreTest` |
| Something changes after approval | The approval belongs to one hash; moved bases void it | `make chaos` |
| Someone rewrites history | The application's database role cannot change or delete audit events | `IncidentStoreTest` |
| Instructions hidden in the data | Assume they work on the model. There is no dangerous tool, and the verifier never reads the explanation. One benchmark fault has such a note | `BENCHMARK.md` |
| A web page makes the console approve something | Strict cookie, and requests from another origin are refused | by hand, in a browser |

## Not protected here
This runs on one laptop, with every port bound to `127.0.0.1`. Before real use:
- **Nessie, Temporal and Kafka have no login.** Any local process can move `main` or put work on a queue. The agent's *worker* could too; its code does
  not, and the model cannot make it. Each service needs its own identity, and only the control plane and the pipeline run may write `main`.
- **The Python services and ingest share one storage key,** and it can write. Nessie's rules would cover only the catalog, so the storage needs its own.
- **The passwords are in the repository.** They are throwaway values for local containers. The console signs people in with two fixed accounts.
- **An approver can be fooled.** The console shows what changed and what was checked, but a person who always clicks Approve adds nothing.
- **A repair that is right today and wrong next month** passes. So does whatever the verifier's authors did not think of: see the held-out faults.
- **Real patient data was never used.** Transcripts and traces hold query results. With real data they would fall under the same rules as the data.
