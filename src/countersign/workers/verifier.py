"""The verifier's worker. It rebuilds a patch by itself, on its own data branch, and that rebuild is what gets merged.

python -m countersign.workers.verifier
"""

from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path

import duckdb
from temporalio import activity

from ..changes import changes
from ..contracts import Incident, Proposal
from ..lake.tables import differences, publish, snapshot
from ..telemetry import span
from ..verifier.verify import verify as run_checks
from .base import PIPELINE_REPO, nessie, room, serve, while_alive

LAYERS = ("bronze", "silver", "gold", "published")


def _git(*args: str, cwd: Path, **kw) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, **kw).stdout.strip()


def _commit_patch(proposal: Proposal, incident: Incident, branch: str, here: Path) -> str:
    """Put the patch on its own branch of the pipeline repository. The same patch always gives the same commit."""
    clone = here / "commit"
    _git("clone", "-q", str(PIPELINE_REPO), str(clone), cwd=here)
    _git("checkout", "-q", "-B", branch, proposal.base_commit, cwd=clone)
    subprocess.run(
        ["git", "apply", "--index", "-"], cwd=clone, input=proposal.patch, text=True, check=True, capture_output=True
    )
    when = _git("log", "-1", "--format=%cI", cwd=clone)
    who = {f"GIT_{role}_{k}": v for role in ("AUTHOR", "COMMITTER")
           for k, v in {"NAME": "Countersign", "EMAIL": "countersign@example.invalid", "DATE": when}.items()}  # fmt: skip
    message = (
        f"Repair {incident.metric} at {incident.facility_code}\n\nIncident: {incident.id}\nCause: {proposal.root_cause}"
    )
    _git("-c", "commit.gpgsign=false", "commit", "-q", "-m", message, cwd=clone, env={**os.environ, **who})
    _git("push", "-q", "--force", "origin", branch, cwd=clone)
    return _git("rev-parse", "HEAD", cwd=clone)


def _verify(request: dict) -> dict:
    incident, proposal = Incident.from_dict(request["incident"]), Proposal.from_dict(request["proposal"])
    catalog = nessie()
    branch = f"{incident.id}-a{request['attempt']}-r{request['round']}"
    with room("verify-work") as here:
        if branch in catalog.branches():  # left behind by a try that died
            catalog.delete(branch)
        code_base = _git("rev-parse", "refs/heads/main", cwd=PIPELINE_REPO)
        if code_base != proposal.base_commit:
            proposal = _rebase(proposal, code_base, here)
        data_base = catalog.create(branch)
        warehouse, rebuilt = here / "warehouse.duckdb", here / "rebuilt.duckdb"
        snapshot(catalog, branch, warehouse, LAYERS)
        with span("rebuild and check") as shown_as:
            verdict = run_checks(incident, proposal, PIPELINE_REPO, warehouse, keep=rebuilt)
            shown_as.set_attribute("result", verdict.result)
            for check in verdict.checks:
                shown_as.set_attribute(f"check.{check['name']}", check["status"])
        shown = _changes(incident, warehouse, rebuilt)
        if verdict.result == "REJECT" or proposal.outcome != "patch":
            catalog.delete(branch)
            return {"verdict": verdict.to_dict(), "build": None, "changes": shown}
        code_commit = _commit_patch(proposal, incident, branch, here)
        data_commit = publish(catalog, branch, rebuilt)
        build = {"code_base": code_base, "code_commit": code_commit, "data_base": data_base, "data_commit": data_commit,
                 "data_branch": branch}  # fmt: skip
        return {"verdict": verdict.to_dict(), "build": build, "changes": shown}


def _changes(incident: Incident, before: Path, after: Path) -> dict | None:
    """For the person who decides. A rebuild that cannot be shown must not stop the verdict from being saved."""
    try:
        return changes(incident, before, after if after.exists() else None)
    except duckdb.Error as why:
        activity.logger.warning("cannot show what changed: %s", why)
        return None


def _rebase(proposal: Proposal, onto: str, here: Path) -> Proposal:
    """Main moved. Try the same diff on the new code; if it does not apply, the verifier will say so."""
    return Proposal.from_dict({**proposal.to_dict(), "base_commit": onto})


@activity.defn(name="verify")
async def verify(request: dict) -> dict:
    return await while_alive(asyncio.to_thread(_verify, request))


def _reconcile(build: dict) -> dict:
    catalog = nessie()
    if _git("rev-parse", "refs/heads/main", cwd=PIPELINE_REPO) != build["code_commit"]:
        return {"ok": False, "detail": "code main is not the verified commit"}
    with room("verify-work") as here:
        merged, verified = here / "main.duckdb", here / "verified.duckdb"
        snapshot(catalog, "main", merged, LAYERS)
        snapshot(catalog, build["data_branch"], verified, LAYERS)
        different = differences(merged, verified)
    return {
        "ok": not different,
        "detail": f"tables differ from what was verified: {', '.join(different)}" if different else "",
    }


@activity.defn(name="reconcile")
async def reconcile(build: dict) -> dict:
    return await while_alive(asyncio.to_thread(_reconcile, build))


@activity.defn(name="discard")
async def discard(build: dict) -> None:
    def work():
        catalog = nessie()
        if build["data_branch"] in catalog.branches():
            catalog.delete(build["data_branch"])
        ref = f"refs/heads/{build['data_branch']}"
        subprocess.run(["git", "update-ref", "-d", ref], cwd=PIPELINE_REPO, check=True, capture_output=True)

    await while_alive(asyncio.to_thread(work))


if __name__ == "__main__":
    asyncio.run(serve("verifier", [verify, reconcile, discard]))
