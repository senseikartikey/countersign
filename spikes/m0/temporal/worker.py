import asyncio, pathlib
from dataclasses import dataclass
from temporalio import activity
from temporalio.client import Client
from temporalio.worker import Worker


@dataclass
class Request:
    incidentId: str
    attempt: int


@activity.defn(name="verify")
async def verify(r: Request) -> dict:
    n = activity.info().attempt
    pathlib.Path("started").write_text(str(n))
    for _ in range(8):            # long enough to be killed half-way
        activity.heartbeat()
        await asyncio.sleep(0.5)
    return {"incidentId": r.incidentId, "verdict": "REJECT", "failedChecks": ["masking_scan"], "activityAttempt": n}


async def main():
    c = await Client.connect("127.0.0.1:7233")
    await Worker(c, task_queue="verifier-py", activities=[verify]).run()

asyncio.run(main())
