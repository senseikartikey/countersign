"""Round trip through the real catalog. Needs `make up`."""

import uuid

import pytest
import requests

from countersign.bench.grader import compare_gold
from countersign.lake.nessie import NO_COMMITS, BaseMoved, Nessie
from countersign.lake.tables import connect, publish, snapshot
from countersign.runner.dbt import run_dbt


def _up():
    try:
        return requests.get("http://127.0.0.1:19120/api/v2/config", timeout=2).ok
    except requests.RequestException:
        return False


pytestmark = [pytest.mark.lake, pytest.mark.docker, pytest.mark.skipif(not _up(), reason="run `make up` first")]


@pytest.fixture
def branches():
    nessie, made = Nessie(), []

    def make(source="main"):
        name = f"test-{uuid.uuid4().hex[:8]}"
        nessie.create(name, source=source)
        made.append(name)
        return name

    yield nessie, make
    for name in made:
        nessie.delete(name)


def test_snapshot_build_publish_matches_the_twin(built, bench_root, branches):
    nessie, make = branches
    b, trunk = built("acuity_codes_reversed"), make()
    publish(nessie, trunk, b.answer / "twin.duckdb", schemas=("bronze",))
    local = bench_root / "from-lake.duckdb"
    local.unlink(missing_ok=True)
    snapshot(nessie, trunk, local)
    assert run_dbt(b.pipeline, local).ok
    base = nessie.head(trunk)
    after = publish(nessie, trunk, local)
    log = requests.get(f"{nessie.base_url}/api/v2/trees/{trunk}@{after}/history", timeout=10).json()["logEntries"]
    assert log[1]["commitMeta"]["hash"] == base, "a publish must be exactly one commit"
    back = bench_root / "back.duckdb"
    back.unlink(missing_ok=True)
    snapshot(nessie, trunk, back, schemas=("gold",))
    assert compare_gold(back, b.answer / "twin.duckdb").same


def test_the_first_publish_ever_works(built, bench_root, branches):
    """In a new catalog `main` has no commits, and Nessie cannot merge without a common ancestor."""
    nessie, _ = branches
    b, name = built("acuity_codes_reversed"), f"test-{uuid.uuid4().hex[:8]}"
    empty = {"type": "BRANCH", "name": "main", "hash": NO_COMMITS}
    nessie._call("POST", "trees", params={"name": name, "type": "BRANCH"}, json=empty)
    try:
        first = publish(nessie, name, b.answer / "twin.duckdb", schemas=("gold",))
        assert first == nessie.head(name) != NO_COMMITS
        back = bench_root / "first.duckdb"
        back.unlink(missing_ok=True)
        snapshot(nessie, name, back, schemas=("gold",))
        assert compare_gold(back, b.answer / "twin.duckdb").same
    finally:
        nessie.delete(name)


def test_merge_is_refused_once_the_target_moves(branches):
    nessie, make = branches
    trunk = make()
    con = connect(nessie, trunk)
    con.execute("CREATE SCHEMA lake.t_guard")
    con.execute("CREATE TABLE lake.t_guard.a AS SELECT 1 AS x")
    con.execute("CREATE TABLE lake.t_guard.b AS SELECT 1 AS x")
    verified = nessie.head(trunk)
    incident = make(trunk)
    connect(nessie, incident).execute("INSERT INTO lake.t_guard.a VALUES (2)")
    connect(nessie, trunk).execute("INSERT INTO lake.t_guard.b VALUES (2)")  # another table: Nessie would allow it
    with pytest.raises(BaseMoved):
        nessie.merge(incident, into=trunk, verified_base=verified)


def test_reset_undoes_a_merge(branches):
    nessie, make = branches
    trunk = make()
    con = connect(nessie, trunk)
    con.execute("CREATE SCHEMA lake.t_undo")
    con.execute("CREATE TABLE lake.t_undo.a AS SELECT 1 AS x")
    base, incident = nessie.head(trunk), make(trunk)
    connect(nessie, incident).execute("INSERT INTO lake.t_undo.a VALUES (2)")
    nessie.merge(incident, into=trunk, verified_base=base)
    count = "SELECT count(*) FROM lake.t_undo.a"
    assert connect(nessie, trunk).execute(count).fetchone() == (2,)
    nessie.reset(trunk, base)
    assert connect(nessie, trunk).execute(count).fetchone() == (1,)


def test_main_cannot_be_deleted():
    with pytest.raises(ValueError):
        Nessie().delete("main")
