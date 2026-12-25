"""The pipeline run and the incidents share one lock. Needs `make up`, and `make control` once for the tables."""

import uuid

import psycopg
import pytest

from countersign.runner.lock import DATABASE, PIPELINE, pipeline_lock

CONTROL = "postgresql://control_app:control-app-dev@127.0.0.1:5433/control"


def _ready():
    try:
        with psycopg.connect(DATABASE, connect_timeout=2) as db:
            db.execute("SELECT 1 FROM pipeline_lock")
        return True
    except psycopg.Error:
        return False


pytestmark = [pytest.mark.lake, pytest.mark.skipif(not _ready(), reason="run `make up` and `make control` first")]


@pytest.fixture
def merging():
    """An incident in the middle of its merge."""
    holder = f"inc-test-{uuid.uuid4().hex[:8]}"
    with psycopg.connect(CONTROL, autocommit=True) as db:
        db.execute("INSERT INTO pipeline_lock (pipeline, holder) VALUES (%s, %s)", (PIPELINE, holder))
        yield
        db.execute("DELETE FROM pipeline_lock WHERE holder = %s", (holder,))


def test_a_run_waits_for_a_merge(merging):
    with pytest.raises(TimeoutError), pipeline_lock("run-a", patience=1):
        pytest.fail("two holders at once")


def test_one_run_at_a_time_and_nothing_left_behind():
    with pipeline_lock("run-a"), pytest.raises(TimeoutError), pipeline_lock("run-b", patience=0):
        pytest.fail("two holders at once")
    with pipeline_lock("run-b", patience=0):
        pass


def test_a_run_cannot_release_the_lock_of_an_incident(merging):
    with psycopg.connect(DATABASE) as db, pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.execute("DELETE FROM pipeline_lock")
