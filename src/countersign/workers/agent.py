"""The agent's worker. It copies the lake to a private file and starts the tool server.

The model never gets near a key. This process does have the storage key, and the local catalog has no login, so locally only
the code keeps it from writing to main. See docs/THREAT_MODEL.md, "Not protected here".

AGENT_MODEL=gpt-oss:20b python -m countersign.workers.agent
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import StdioServerParameters
from temporalio import activity

from ..agent.loop import investigate as run_agent
from ..agent.models import Ollama, Scripted
from ..contracts import Incident
from ..lake.tables import snapshot
from ..telemetry import Traced
from .base import PIPELINE_REPO, nessie, room, serve, while_alive

TRANSCRIPTS = Path(os.environ.get("TRANSCRIPTS", Path.home() / ".local/share/countersign/transcripts"))


def _model():
    name = os.environ.get("AGENT_MODEL", "gpt-oss:20b")
    if name.startswith("script:"):  # a recorded list of steps, for tests and demos without AI
        steps = json.loads(Path(name.removeprefix("script:")).read_text())
        return Scripted("scripted", [s if isinstance(s, str) else (s[0], s[1]) for s in steps])
    return Ollama(name)


@activity.defn(name="investigate")
async def investigate(request: dict) -> dict:
    return await while_alive(_investigate(request))


async def _investigate(request: dict) -> dict:
    incident, model = Incident.from_dict(request["incident"]), Traced(_model())
    with room("work") as here:
        warehouse, workspace = here / "warehouse.duckdb", here / "workspace"
        await asyncio.to_thread(snapshot, nessie(), "main", warehouse, ("bronze", "silver", "gold", "published"))
        (here / "incident.json").write_text(json.dumps(incident.to_dict()))
        server = StdioServerParameters(
            command=sys.executable,
            args=["-m", "countersign.toolserver.server", str(here / "incident.json"), str(PIPELINE_REPO),
                  str(warehouse), str(workspace)],
        )  # fmt: skip
        transcript = await run_agent(incident, server, model, failed_checks=request["failed_checks"])
        TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
        (TRANSCRIPTS / f"{incident.id}-a{request['attempt']}.json").write_text(transcript.to_json())
        if transcript.ended in ("model_error", "tool_server_error"):
            raise RuntimeError(f"{transcript.ended}: {transcript.detail}")  # not the agent's answer; try again
        submitted = workspace / "proposal.json"
        proposal = json.loads(submitted.read_text()) if transcript.ended == "submitted" else None
        return {"ended": transcript.ended, "proposer": f"agent:{model.name}", "proposal": proposal}


if __name__ == "__main__":
    asyncio.run(serve("agent", [investigate]))
