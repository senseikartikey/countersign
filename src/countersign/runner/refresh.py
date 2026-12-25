"""One pipeline run: take in what has landed, build with the code on main, and publish both together.

Hospital events land on their own branch, so main stands still between runs and an approval stays valid (ADR 0003).

python -m countersign.runner.refresh
"""

from __future__ import annotations

import subprocess
import sys
import uuid

from ..lake.nessie import Nessie
from ..lake.tables import connect, publish, snapshot
from ..telemetry import span, tracing
from ..workers.base import PIPELINE_REPO, nessie, room
from .dbt import run_dbt
from .lock import pipeline_lock

LANDING = "landing"
RUN = "run-"


def restart_landing(catalog: Nessie) -> None:
    """Make the landing branch equal to main. For setting up; anything that has landed and was not taken in is lost."""
    if LANDING in catalog.branches():
        catalog.delete(LANDING)
    catalog.create(LANDING)


def refresh() -> str:
    """Returns the new commit on main. Until every test has passed, readers see the old events and the old report."""
    catalog, branch = nessie(), RUN + uuid.uuid4().hex[:8]
    with span("pipeline run"), pipeline_lock(branch), room("refresh") as here:
        for left_over in [b for b in catalog.branches() if b.startswith(RUN)]:  # from a run that died; we hold the lock
            catalog.delete(left_over)
        base = catalog.create(branch)
        try:
            catalog.take_in(LANDING, branch)
            warehouse, project = here / "warehouse.duckdb", here / "pipeline"
            snapshot(catalog, branch, warehouse, ("bronze",))
            subprocess.run(["git", "clone", "-q", str(PIPELINE_REPO), str(project)], check=True)
            run = run_dbt(project, warehouse)
            if not run.ok:
                raise RuntimeError(f"not published: {', '.join(run.failures) or run.log[-500:]}")
            publish(catalog, branch, warehouse)
            return catalog.merge(branch, into="main", verified_base=base)
        finally:
            catalog.delete(branch)


def landed() -> int:
    """How many events the landing branch holds, taken in or not."""
    con = connect(nessie(), LANDING, read_only=True)
    try:
        return con.execute("SELECT count(*) FROM lake.bronze.raw_ed_events").fetchone()[0]
    finally:
        con.close()


def main() -> None:
    with tracing("pipeline"):
        try:
            print(f"main is now {refresh()[:12]}")
        except (RuntimeError, TimeoutError) as why:
            sys.exit(str(why))


if __name__ == "__main__":
    main()
