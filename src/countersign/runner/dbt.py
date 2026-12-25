"""Run an untrusted dbt project against a warehouse file, in a container with nothing to reach and nothing to steal."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path

IMAGE = "countersign-runner"


@dataclass(frozen=True)
class RunResult:
    ok: bool  # every table was built and every test passed
    built: bool = False  # every table was built, whatever the tests said
    failures: list[str] = field(default_factory=list)  # names of failed models, seeds and tests
    log: str = ""
    timed_out: bool = False


def command(name: str, project: Path, work: Path) -> list[str]:
    return [
        "docker", "run", "--rm", "--name", name,
        "--network", "none",
        "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--memory", "1g", "--cpus", "2", "--pids-limit", "256",
        "--tmpfs", "/tmp", "--tmpfs", "/home/runner/.dbt:mode=1777",
        "-e", "WAREHOUSE_FILE=/work/warehouse.duckdb",
        "-v", f"{project.resolve()}:/project:ro", "-v", f"{work.resolve()}:/work", "-w", "/project",
        IMAGE, "build", "--profiles-dir", ".", "--target-path", "/work/target", "--log-path", "/work/logs",
    ]  # fmt: skip


def run_dbt(project: Path, warehouse: Path, *, timeout_s: int = 180) -> RunResult:
    """Build and test `project` on a copy of `warehouse`, and copy the result back if every table was built.

    A failing test does not stop the copy (the caller sees it in `failures`). A failing model does.
    The original file is never opened by the container.
    """
    # Colima shares the home folder with its VM, not the system temp folder.
    root = Path.home() / ".cache" / "countersign" / "runs"
    root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=root))
    try:
        work.chmod(0o777)
        copy = work / "warehouse.duckdb"
        shutil.copyfile(warehouse, copy)
        copy.chmod(0o666)
        name = f"countersign-run-{uuid.uuid4().hex[:12]}"
        try:
            p = subprocess.run(command(name, project, work), capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], capture_output=True)
            return RunResult(False, log="timed out", timed_out=True)
        log = (p.stdout + p.stderr)[-8000:]
        results = work / "target" / "run_results.json"
        if not results.exists():
            return RunResult(False, log=log)
        rows = json.loads(results.read_text())["results"]
        failures = [r["unique_id"] for r in rows if r["status"] not in ("success", "pass", "warn")]
        built = not any(f.startswith(("model.", "seed.")) for f in failures)
        if built:
            shutil.copyfile(copy, warehouse)
        return RunResult(p.returncode == 0 and not failures, built, failures, log)
    finally:
        shutil.rmtree(work, ignore_errors=True)
