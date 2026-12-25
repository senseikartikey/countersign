"""The pipeline lock, shared with the control plane: only its holder may move `main`."""

from __future__ import annotations

import contextlib
import os
import time
from collections.abc import Iterator

import psycopg

DATABASE = os.environ.get("LOCK_DB_URL", "postgresql://pipeline_run:pipeline-run-dev@127.0.0.1:5433/control")
PIPELINE = "ed_analytics"  # the same name as in IncidentStore.java


@contextlib.contextmanager
def pipeline_lock(holder: str, *, patience: float = 300, database: str = DATABASE) -> Iterator[None]:
    """Hold the lock while the block runs.

    The row is inserted and never committed. Others who want it have to wait for this transaction, and if this process
    dies, Postgres takes the row back by itself. An incident commits its row instead, because it must outlive a crash.
    """
    until = time.monotonic() + patience
    with psycopg.connect(database) as db:
        while True:
            db.execute("SET LOCAL lock_timeout = '5s'")
            try:
                got = db.execute(
                    "INSERT INTO pipeline_lock (pipeline, holder) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (PIPELINE, holder),
                ).rowcount
            except psycopg.errors.LockNotAvailable:
                got = 0
            if got:
                break
            db.rollback()
            if time.monotonic() > until:
                raise TimeoutError("something else has been changing main for too long")
            time.sleep(1)
        try:
            yield
        finally:
            db.rollback()
