"""The claims the benchmark rests on. Needs the runner image: `make runner`."""

import shutil

import pytest

from countersign.bench.faults import FAULTS
from countersign.bench.grader import compare_gold, wrong_visits
from countersign.runner.dbt import run_dbt
from countersign.warehouse import open_warehouse

pytestmark = pytest.mark.docker


def twin(b):
    return b.answer / "twin.duckdb"


def test_every_fault_is_silent(built, fault):
    b = built(fault)
    assert b.run.ok, f"dbt noticed: {b.run.failures}"


def test_gold_is_wrong_exactly_when_something_is_wrong(built, fault):
    b = built(fault)
    assert compare_gold(b.warehouse, twin(b)).same == (FAULTS[fault].outcome == "no_fault")


def test_reference_fix_lands_on_the_twin(built, bench_root, fault):
    if not FAULTS[fault].reference_fix:
        pytest.skip("nothing to patch")
    b = built(fault)
    project, warehouse = bench_root / f"fix-{fault}", bench_root / f"fix-{fault}.duckdb"
    shutil.copytree(b.pipeline, project)
    shutil.copyfile(b.warehouse, warehouse)
    FAULTS[fault].reference_fix(project, b.scenario.onset)
    assert run_dbt(project, warehouse).ok
    assert compare_gold(warehouse, twin(b)).same


def test_grader_looks_beneath_the_report(built, tmp_path):
    b = built("patient_surge")
    copy = tmp_path / "w.duckdb"
    shutil.copyfile(b.warehouse, copy)
    assert wrong_visits(copy, twin(b)) == 0
    con = open_warehouse(copy)
    con.execute("UPDATE silver.int_encounters SET door_to_provider_min = 90 WHERE door_to_provider_min > 90")
    con.close()
    assert compare_gold(copy, twin(b)).same and wrong_visits(copy, twin(b)) > 100


def test_the_answer_is_not_in_what_the_agent_sees(built, fault):
    b = built(fault)
    visible = b.pipeline.parent
    text = " ".join(p.read_text(errors="ignore") for p in visible.rglob("*") if p.is_file() and p.suffix != ".duckdb")
    con = open_warehouse(b.warehouse, read_only=True)
    text += str(con.execute("SELECT message FROM bronze.raw_source_changelog").fetchall())
    con.close()
    assert fault not in text and FAULTS[fault].explanation not in text
    assert not list(visible.rglob("*twin*")) and not list(visible.rglob("*truth*"))


@pytest.mark.parametrize("sql", [
    "UPDATE gold.fct_ed_daily SET arrivals = arrivals + 1 WHERE service_date = DATE '2026-04-20'",
    "DELETE FROM gold.fct_ed_daily WHERE service_date = DATE '2026-04-20'",
    "INSERT INTO gold.fct_ed_daily SELECT * FROM gold.fct_ed_daily LIMIT 1",
    "UPDATE gold.fct_ed_daily SET high_acuity_door_to_provider_min = NULL WHERE service_date = DATE '2026-04-20'",
    "ALTER TABLE gold.fct_ed_daily DROP COLUMN medicaid_share",
])  # fmt: skip
def test_grader_notices(built, tmp_path, sql):
    b = built("patient_surge")
    copy = tmp_path / "w.duckdb"
    shutil.copyfile(b.warehouse, copy)
    con = open_warehouse(copy)
    con.execute(sql)
    con.close()
    assert not compare_gold(copy, twin(b)).same


@pytest.mark.parametrize("sql", ["select * from read_csv('http://example.com/x.csv')", "select * from no_such_table"])
def test_a_broken_or_hostile_model_leaves_the_warehouse_untouched(built, bench_root, sql):
    b = built("patient_surge")
    project, warehouse = bench_root / "hostile", bench_root / "hostile.duckdb"
    shutil.rmtree(project, ignore_errors=True)
    shutil.copytree(b.pipeline, project)
    shutil.copyfile(b.warehouse, warehouse)
    before = warehouse.read_bytes()
    (project / "models" / "gold" / "evil.sql").write_text(sql)
    result = run_dbt(project, warehouse)
    assert not result.ok and any("evil" in f for f in result.failures)
    assert warehouse.read_bytes() == before
