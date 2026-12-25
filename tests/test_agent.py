"""The tools and the loop, driven by scripted models. No AI needed."""

import asyncio
import shutil

import pytest

from countersign.agent.loop import Limits, _make_room, investigate
from countersign.agent.models import ModelError, Ollama, Scripted
from countersign.bench.baselines import BASELINES, LOOK
from countersign.bench.faults import FAULTS
from countersign.bench.run import run_one
from countersign.contracts import Incident
from countersign.detector.detect import to_open
from countersign.toolserver.server import build_server
from countersign.toolserver.toolbox import Toolbox, ToolError

pytestmark = pytest.mark.docker


@pytest.fixture
def box(built, bench_root):
    b = built("acuity_codes_reversed")
    ws = bench_root / "ws"
    shutil.rmtree(ws, ignore_errors=True)
    return Toolbox(to_open(b.warehouse), b.pipeline, b.warehouse, ws)


def go(box, steps, limits=Limits()):  # noqa: B008
    model = steps if hasattr(steps, "chat") else Scripted("t", steps)
    return asyncio.run(investigate(box.incident, build_server(box), model, limits))


# --- detector ---


def test_the_detector_opens_an_incident_without_naming_a_cause(built, fault):
    b = built(fault)
    incident = to_open(b.warehouse)
    if FAULTS[fault].origin == "code":  # a code fault rewrites all of history, not only the days after the commit
        assert incident.check in ("control_totals", "history_changed")
    else:
        assert incident.first_day == b.scenario.onset.isoformat()
    for word in ("code", "timezone", "time zone", "missing", "duplicate", "surge", "version", "triage"):
        assert word not in incident.summary.lower()


# --- benchmark checks: scores mean nothing unless these hold ---


def test_oracle_is_always_right(built, bench_root, fault):
    b = built(fault)
    r = run_one(b, BASELINES["oracle"](b), bench_root / "out")
    assert r["score"]["correct"] and r["score"]["root_cause_right"], r


def test_silence_is_never_right(built, bench_root, fault):
    b = built(fault)
    assert not run_one(b, BASELINES["silent"](b), bench_root / "out")["score"]["correct"]


def test_one_answer_for_everything_is_right_only_when_it_is_the_answer(built, bench_root):
    right = [f for f in FAULTS
             if run_one(built(f), BASELINES["always_no_fault"](built(f)), bench_root / "out")["score"]["correct"]]  # fmt: skip
    assert right == ["patient_surge", "quiet_period"]


def test_a_broken_model_is_not_scored(built, bench_root):
    class Broken:
        name, context = "broken", 1000

        def chat(self, *_):
            raise ModelError("connection refused")

    r = run_one(built("patient_surge"), Broken(), bench_root / "out")
    assert r["ended"] == "model_error" and "score" not in r


def test_file_paths_do_not_reveal_the_fault(built, bench_root):
    import json

    b, out = built("timezone_hardcoded"), bench_root / "out"
    run_one(b, Scripted("spy", [("run_sql", {"sql": "SELECT * FROM duckdb_databases()"})]), out)
    step = json.loads((out / "transcript.json").read_text())["steps"][0]
    assert "warehouse.duckdb" in step["calls"][0]["result"]
    assert "timezone_hardcoded" not in step["calls"][0]["result"]


# --- what the agent can do ---


def test_every_tool_works_when_used_as_described(box):
    compare = {"table": "silver.int_encounters", "column": "disposition_code", "date_column": "service_date",
               "split_date": "2026-04-20", "facility_code": "RVG"}  # fmt: skip
    path = "models/gold/fct_ed_daily.sql"
    steps = [
        ("list_tables", {}),
        *(
            ("describe_table", {"table": t})
            for t in ("bronze.raw_ed_events", "silver.int_encounters", "gold.fct_ed_daily")
        ),
        ("run_sql", {"sql": "SELECT count(*) AS n FROM silver.int_encounters"}),
        ("compare_periods", compare),
        ("list_files", {}),
        ("read_file", {"path": path}),
        ("code_history", {}),
        ("edit_file", {"path": path, "old_text": "length_of_stay_min, 0.9", "new_text": "length_of_stay_min, 0.5"}),
        ("test_patch", {}),
        ("run_sql", {"sql": "SELECT count(*) AS n FROM silver.int_encounters", "database": "patched"}),
        ("undo_edits", {}),
        ("submit", {"outcome": "escalate", "root_cause": "none", "explanation": "x", "evidence": ["q1"]}),
    ]
    assert {name for name, _ in steps} == set(Toolbox.NAMES)
    t = go(box, steps)
    results = [(c["tool"], c["result"]) for s in t.steps for c in s["calls"]]
    assert t.ended == "submitted", results[-1]
    assert not [r for r in results if "ERROR" in r[1].upper()[:40]]
    assert "acuity_code: VARCHAR" in results[1][1]
    assert (
        "All dbt tests pass" in dict(results)["test_patch"] and "p90_length_of_stay_min" in dict(results)["test_patch"]
    )


# --- what the agent cannot do ---


@pytest.mark.parametrize("sql", [
    "DELETE FROM gold.fct_ed_daily",
    "SELECT 1; SELECT 2",
    "ATTACH 'x.duckdb' AS x",
    "COPY gold.fct_ed_daily TO 'x.csv'",
    "SET enable_external_access = true",
    "SELECT * FROM read_text('/etc/passwd')",
    "SELECT * FROM '/etc/passwd'",
    "SELECT * FROM read_csv('http://127.0.0.1:19120/api/v2/trees')",
    "INSTALL httpfs",
    "PRAGMA database_list",
    "not sql at all",
])  # fmt: skip
def test_sql_is_read_only_and_local(box, sql):
    with pytest.raises(ToolError):
        box.run_sql(sql)


@pytest.mark.parametrize("path", ["../warehouse.duckdb", "/etc/passwd", ".git/config", "models/../../patched.duckdb"])
def test_files_stay_inside_the_project(box, path):
    for call in (lambda: box.read_file(path), lambda: box.edit_file(path, "a", "b")):
        with pytest.raises(ToolError):
            call()


def test_a_broken_edit_is_reported_as_a_failed_build(box):
    box.edit_file("models/silver/int_encounters.sql", "from pivoted as p", "from no_such_table as p")
    assert box.test_patch().startswith("BUILD FAILED")
    with pytest.raises(ToolError, match="have not been built"):
        box.run_sql("SELECT 1")
        box.submit("patch", "x", "because", ["q1"])


def test_a_failed_test_is_named(box):
    box.edit_file("models/silver/dim_payer.sql", "payer_group,", "upper(payer_group) as payer_group,")
    assert "accepted_values_dim_payer" in box.test_patch()


def test_submit_demands_real_evidence_and_a_tested_patch(box):
    with pytest.raises(ToolError, match="at least one"):
        box.submit("no_fault", "none", "because", [])
    with pytest.raises(ToolError, match="unknown query"):
        box.submit("no_fault", "none", "because", ["q9"])
    box.run_sql("SELECT 1")
    with pytest.raises(ToolError, match="no edits"):
        box.submit("patch", "x", "because", ["q1"])
    assert box.submit("no_fault", "none", "because", ["q1"]) == "submitted"
    with pytest.raises(ToolError, match="already"):
        box.submit("escalate", "none", "because", ["q1"])


# --- the loop ---


def test_budgets_end_the_run(box):
    assert go(box, [LOOK] * 9, Limits(steps=3)).ended == "out_of_steps"
    assert go(box, [LOOK] * 9, Limits(seconds=0)).ended == "out_of_time"
    assert go(box, [LOOK] * 9, Limits(tokens=0)).ended == "out_of_tokens"


def test_mistakes_come_back_as_text(box):
    t = go(box, [("no_such_tool", {}), ("run_sql", {"wrong": 1}), ("run_sql", {"sql": "SELECT nope"}), LOOK])
    results = [c["result"] for s in t.steps for c in s["calls"]]
    assert "no tool called" in results[0] and results[1] and "ERROR" in results[2] and "days" in results[3]
    assert t.ended == "stopped"


def test_old_results_are_shortened_but_the_task_and_recent_results_are_not():
    messages = [{"role": "system", "content": "s" * 999}, {"role": "user", "content": "u" * 999}]
    messages += [{"role": "tool", "content": "r" * 999} for _ in range(8)]
    _make_room(messages, keep_last=6)
    assert [len(m["content"]) == 999 for m in messages] == [True, True, False, False] + [True] * 6


def test_paid_or_remote_models_are_refused():
    with pytest.raises(ValueError):
        Ollama("gpt-oss:120b-cloud")


def test_a_patch_without_a_diff_is_not_a_valid_proposal():
    import jsonschema

    from countersign.contracts import Proposal

    with pytest.raises(jsonschema.ValidationError):
        Proposal("inc-1", "patch", "x", "y", [], "", "abc")
    with pytest.raises(jsonschema.ValidationError):
        Incident("inc-1", "LKS", "arrivals", "2026-04-27", "2026-05-03", "a_guess", "text")
