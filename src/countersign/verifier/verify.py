"""Decide whether a proposal has been proven. No AI, no answer key, and nothing the agent built is trusted.

PASS          every check held; a person may approve it
INCONCLUSIVE  nothing is wrong, but something needs a person's judgement
REJECT        at least one check failed
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
from collections.abc import Collection
from pathlib import Path

from ..contracts import Incident, Proposal, Verdict
from ..detector.detect import detect, is_far
from ..runner.dbt import run_dbt
from ..toolserver.sql import SqlRejected, query
from ..warehouse import open_warehouse
from . import code, data
from .check import Check

VERSION = "1"


def check_evidence(proposal: Proposal, warehouse: Path) -> Check:
    """Run the quoted queries again and compare the results."""
    if not proposal.evidence:
        return Check("evidence", "fail", "no evidence was given")
    for e in proposal.evidence:
        try:
            again = query(warehouse, e["sql"])
        except SqlRejected as why:
            return Check("evidence", "fail", f"{e['query_id']} does not run: {why}")
        if again.digest != e["result_digest"]:
            if again.truncated or " limit " in e["sql"].lower().replace("\n", " "):
                return Check(
                    "evidence", "unsure", f"{e['query_id']} returns part of a larger result, so it cannot be compared"
                )
            return Check("evidence", "fail", f"{e['query_id']} returns something else than was claimed")
    return Check("evidence", "pass", f"{len(proposal.evidence)} quoted queries give the same results again")


def _series(warehouse: Path, incident: Incident) -> dict[str, float | None]:
    con = open_warehouse(warehouse, read_only=True)
    try:
        return dict(con.execute(f"SELECT service_date::VARCHAR, {incident.metric} FROM gold.fct_ed_daily "
                                "WHERE facility_code = ? ORDER BY 1", [incident.facility_code]).fetchall())  # fmt: skip
    finally:
        con.close()


def check_symptom(incident: Incident, before: Path, after: Path) -> Check:
    """The symptom must exist without the patch and be gone with it, on every day.

    Only this incident's own symptom. Harm done elsewhere is the business of the other checks.
    """
    old, new = ({(i.facility_code, i.metric) for i in detect(w)} for w in (before, after))
    mine = (incident.facility_code, incident.metric)
    what = f"{incident.metric} at {incident.facility_code}"
    if mine not in old:
        return Check("symptom", "fail", "the symptom is not there even without the patch")
    if mine in new:
        return Check("symptom", "fail", f"{what} still looks wrong with the patch")
    was, now = _series(before, incident), _series(after, incident)
    if gone := [d for d, v in was.items() if v is not None and now.get(d) is None]:
        return Check("symptom", "fail", f"{what} has no value any more on {len(gone)} days, from {gone[0]}")
    if incident.check == "level_shift":
        usual = [float(v) for d, v in now.items() if d < incident.first_day and v is not None]
        left = [d for d, v in was.items() if incident.first_day <= d <= incident.last_day
                and v is not None and now[d] == v and is_far(float(v), usual)]  # fmt: skip
        if left:
            return Check(
                "symptom", "fail", f"{what} is unusual on {', '.join(left[:3])} and the patch leaves it as it was"
            )
    return Check("symptom", "pass", "the symptom is there without the patch and gone with it")


def _guard(name: str, fn, *args) -> Check:
    try:
        return fn(*args)
    except Exception as e:  # a check that cannot run has not been passed
        return Check(name, "fail", f"could not be carried out: {str(e)[:200]}")


def _verify_patch(incident, proposal, pipeline, warehouse, tmp, skip, keep) -> list[Check]:
    base, project, rebuilt = tmp / "base", tmp / "patched", tmp / "rebuilt.duckdb"
    for folder in (base, project):
        subprocess.run(["git", "clone", "-q", str(pipeline), str(folder)], check=True)
        subprocess.run(["git", "checkout", "-q", proposal.base_commit], cwd=folder, check=True)
    applied = subprocess.run(["git", "apply", "-"], cwd=project, input=proposal.patch, text=True, capture_output=True)
    if applied.returncode:
        return [Check("policy", "fail", "the patch does not apply to the commit it was written for")]
    files = code.changed_files(project)
    checks = [_guard("policy", code.check_policy, project, files)]
    if checks[0].status == "fail" and "policy" not in skip:
        return checks  # never run code that breaks the rules
    checks.append(_guard("masking", code.check_masking, base, project, files))
    checks.append(check_evidence(proposal, warehouse))
    shutil.copyfile(warehouse, rebuilt)
    run = run_dbt(project, rebuilt)
    if not run.ok:
        return [*checks, Check("build", "fail", f"build or tests failed: {', '.join(run.failures)[:300] or 'see log'}")]
    if keep:
        shutil.copyfile(rebuilt, keep)
    checks.append(Check("build", "pass", "rebuilt from the patch alone; all dbt tests pass"))
    con = open_warehouse(rebuilt, read_only=True)
    try:
        checks += [
            _guard("counts", data.check_counts, con),
            _guard("history", data.check_history, con),
            _guard("consistency", data.check_consistency, con),
            _guard("visits", data.check_visits, con),
            _guard("meaning", data.check_meaning, con, incident.first_day),
        ]
    finally:
        con.close()
    return [*checks, _guard("symptom", check_symptom, incident, warehouse, rebuilt)]


def _verify_claim(incident, proposal, warehouse) -> list[Check]:
    """No patch: test the claim that nothing is wrong, or that nothing can be done."""
    con = open_warehouse(warehouse, read_only=True)
    try:
        missing = data.missing(con, incident.first_day)
        checks = [check_evidence(proposal, warehouse)]
        if proposal.outcome == "escalate":
            found = Check("missing_data", "pass", "; ".join(missing)) if missing else Check(
                "missing_data", "unsure", "nothing went missing, so this may be repairable after all")  # fmt: skip
            return [*checks, found]
        complete = Check("missing_data", "fail", "; ".join(missing)) if missing else Check(
            "missing_data", "pass", "nothing is blank or lost that was here before")  # fmt: skip
        return [
            *checks,
            complete,
            _guard("counts", data.check_counts, con),
            _guard("history", data.check_history, con),
            _guard("consistency", data.check_consistency, con),
            _guard("visits", data.check_visits, con),
            _guard("meaning", data.check_meaning, con, incident.first_day),
        ]
    finally:
        con.close()


def verify(incident: Incident, proposal: Proposal, pipeline: Path, warehouse: Path,
           skip: Collection[str] = (), keep: Path | None = None) -> Verdict:  # fmt: skip
    """`keep` receives the rebuilt warehouse of a patch, so that what gets merged is what was checked.

    `skip` leaves named checks out. Only the benchmark uses it, to measure what each check is worth.
    """
    root = Path.home() / ".cache" / "countersign" / "verify"
    root.mkdir(parents=True, exist_ok=True)
    if proposal.incident_id != incident.id:
        checks = [Check("policy", "fail", "the proposal is about a different incident")]
    elif proposal.outcome == "patch":
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            checks = _verify_patch(incident, proposal, pipeline, warehouse, Path(tmp), skip, keep)
    else:
        checks = _verify_claim(incident, proposal, warehouse)
    checks = [c for c in checks if c.name not in skip]
    status = {c.status for c in checks}
    result = "REJECT" if "fail" in status else "INCONCLUSIVE" if "unsure" in status else "PASS"
    with warehouse.open("rb") as f:
        data_hash = hashlib.file_digest(f, "sha256").hexdigest()
    return Verdict(
        incident.id, result, [{"name": c.name, "status": c.status, "detail": c.detail} for c in checks],
        proposal.base_commit, hashlib.sha256(proposal.patch.encode()).hexdigest(), data_hash, VERSION,
    )  # fmt: skip
