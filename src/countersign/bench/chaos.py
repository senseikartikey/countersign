"""Break the running system at every dangerous moment and check that nothing merges twice or halfway.

    python -m countersign.bench.chaos            needs `make up` and a built control plane; runs its own services

What must hold after every case: the incident ends in a final state; code main and data main both hold the repair, exactly
once, or neither does; gold equals the clean twin if and only if the incident is CLOSED; and the merge lock is free.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import requests

from ..detector.detect import to_open
from ..lake.nessie import Nessie
from ..lake.tables import connect
from ..workers.base import NESSIE, PIPELINE_REPO
from . import client, demo
from .run import CACHE
from .scenario import Scenario

HOME = Path(__file__).resolve().parents[3]
PLAN = CACHE / "demo" / "chaos-plan"
LOGS = CACHE / "demo" / "logs"
STEPS = ("saveVerdict", "takeLock", "checkBases", "mergeCode", "mergeData", "releaseLock")


class Service:
    def __init__(self, name: str, command: list[str], env: dict[str, str]):
        self.name, self.command, self.env, self.process = name, command, {**os.environ, **env}, None

    def start(self) -> None:
        LOGS.mkdir(parents=True, exist_ok=True)
        log = (LOGS / f"{self.name}.log").open("a")
        self.process = subprocess.Popen(self.command, env=self.env, stdout=log, stderr=log, cwd=HOME)

    def kill(self) -> None:
        self.process.kill()
        self.process.wait()

    def died(self) -> bool:
        return self.process.poll() is not None


def services() -> dict[str, Service]:
    java = str(Path(os.environ.get("JAVA_HOME", "/usr")) / "bin" / "java")
    jar = str(HOME / "control-plane" / "target" / "control-plane-0.1.0.jar")
    worker = [sys.executable, "-m"]
    return {
        "control": Service("control", [java, "-Xmx384m", "-jar", jar, "--spring.profiles.active=chaos"], {"CHAOS_PLAN": str(PLAN)}),
        "agent": Service("agent", [*worker, "countersign.workers.agent"], {"AGENT_MODEL": f"script:{demo.SCRIPT}"}),
        "verifier": Service("verifier", [*worker, "countersign.workers.verifier"], {}),
    }  # fmt: skip


def control_is_up(seconds: float = 60) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        with contextlib.suppress(requests.RequestException):
            if requests.get(client.URL, auth=client.VIEWER, timeout=2).ok:
                return
        time.sleep(0.3)
    raise TimeoutError("the control plane did not start")


def revive(running: dict[str, Service]) -> None:
    if running["control"].died():
        running["control"].start()
        control_is_up()


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "--git-dir", str(PIPELINE_REPO), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def someone_else_changes_data() -> None:
    con = connect(Nessie(NESSIE), "main")
    con.execute("INSERT INTO lake.bronze.raw_source_changelog VALUES ('SMV', DATE '2026-05-03', 'Unrelated note')")
    con.close()


def data_merges(incident: str) -> int:
    log = requests.get(f"{NESSIE}/api/v2/trees/main/history?max-records=200", timeout=10).json()["logEntries"]
    return sum(e["commitMeta"]["message"].startswith(f"countersign {incident} ") for e in log)


def _sql(text: str) -> str:
    ps = ["docker", "compose", "-f", "infra/compose.yml", "--env-file", "infra/.env", "exec", "-T", "postgres"]
    done = subprocess.run([*ps, "psql", "-U", "postgres", "control", "-tAc", text], cwd=HOME, check=True,
                          capture_output=True, text=True)  # fmt: skip
    return done.stdout.strip()


def lock_is_free() -> bool:
    return _sql("SELECT count(*) FROM pipeline_lock") == "0"


def leave_nothing_in_the_queue() -> None:
    """These incidents were never real, and nobody should have to scroll past them in the console."""
    mine = "incident_id LIKE 'inc-chaos-%'"
    _sql(f"BEGIN; DELETE FROM audit_event WHERE {mine}; "
         f"DELETE FROM decision WHERE binding IN (SELECT binding FROM verdict WHERE {mine}); "
         f"DELETE FROM verdict WHERE {mine}; DELETE FROM proposal WHERE {mine}; "
         "DELETE FROM incident WHERE id LIKE 'inc-chaos-%'; COMMIT;")  # fmt: skip


def case(kind: str, target: str, running: dict[str, Service]) -> str:
    """Run one incident with one disaster. Returns the final state; raises AssertionError if a rule is broken."""
    PLAN.unlink(missing_ok=True)
    demo.load("acuity_codes_reversed", 1)
    built = CACHE / "demo" / Scenario("acuity_codes_reversed").id / "visible" / "warehouse.duckdb"
    symptom = to_open(built).to_dict() | {"id": f"inc-chaos-{uuid.uuid4().hex[:8]}"}
    incident, before = symptom["id"], git("rev-parse", "main")
    expected = "CLOSED"
    if kind == "crash":
        PLAN.write_text(target)
    if kind == "reconcile fails":
        PLAN.write_text("")
        expected = "ROLLED_BACK"
    revive(running)  # The case before may have crashed after its very last step, when nobody was looking any more.
    requests.post(client.URL, json=symptom, auth=client.VIEWER, timeout=10).raise_for_status()

    if kind == "kill":
        service, state = target.split(" during ")
        client.wait(incident, state)
        running[service].kill()
        time.sleep(1)
        running[service].start()

    decided: set[str] = set()
    moved = tampered = False
    end = time.monotonic() + 400
    while time.monotonic() < end:
        revive(running)
        with contextlib.suppress(requests.RequestException):
            now = client.get(incident)
            state, waiting = now["incident"]["state"], now["awaiting"]
            if state in client.FINAL:
                break
            if kind == "main moves" and waiting and not moved:
                someone_else_changes_data()
                moved = True
            if kind == "reconcile fails" and waiting and not tampered:
                _sabotage(incident)
                tampered = True
            if waiting and waiting not in decided and client.decide(incident, waiting) == 202:
                decided.add(waiting)
        time.sleep(0.1)
    else:
        raise AssertionError(f"stuck in {state}")

    # The last step is recorded before the lock is released, so give the workflow a moment to finish.
    for _ in range(300):
        if lock_is_free():
            break
        revive(running)
        time.sleep(0.2)
    code_merged, merges = git("rev-parse", "main") != before, data_merges(incident)
    assert state == expected, f"ended {state} ({now['incident']['detail']}), expected {expected}"
    assert merges == (state == "CLOSED"), f"{merges} data merges after {state}"
    assert code_merged == (state == "CLOSED"), f"code merged: {code_merged} after {state}"
    assert demo.check() == (state == "CLOSED"), "gold and state disagree"
    assert lock_is_free(), "the lock was never released"
    if kind == "main moves":
        assert len(decided) == 2, "an approval survived a change of main"
    if kind == "crash":
        assert not PLAN.exists(), "the crash never happened"
    return state


def _sabotage(incident: str) -> None:
    """Change the verified branch after the verdict. The merge uses the verified commit, so main will not match the branch."""
    catalog = Nessie(NESSIE)
    branch = next(b for b in catalog.branches() if b.startswith(incident))
    con = connect(catalog, branch)
    con.execute("DELETE FROM lake.gold.fct_ed_daily WHERE facility_code = 'SMV'")
    con.close()


CASES = [
    ("nothing", ""),
    *(("crash", f"{when} {step}") for step in STEPS for when in ("before", "after")),
    ("kill", "agent during INVESTIGATING"),
    ("kill", "verifier during VERIFYING"),
    ("kill", "control during INVESTIGATING"),
    ("kill", "control during AWAITING_APPROVAL"),
    ("main moves", ""),
    ("reconcile fails", ""),
]  # fmt: skip


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--only", default="")
    a = p.parse_args()
    running, failures = services(), 0
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    PLAN.unlink(missing_ok=True)
    try:
        for s in running.values():
            s.start()
        control_is_up()
        for kind, target in CASES:
            name = f"{kind} {target}".strip()
            if a.only not in name:
                continue
            began = time.monotonic()
            try:
                outcome = "ok    " + case(kind, target, running)
            except (AssertionError, TimeoutError) as e:
                failures += 1
                outcome = f"BROKEN {e}"
            print(f"{name:42} {outcome}  ({time.monotonic() - began:.0f}s)", flush=True)
    finally:
        for s in running.values():
            if s.process and not s.died():
                s.kill()
    if not failures:  # otherwise they are the evidence
        leave_nothing_in_the_queue()
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
