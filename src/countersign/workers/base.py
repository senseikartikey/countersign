"""What both Python workers share: settings, private working folders, and heartbeats."""

from __future__ import annotations

import asyncio
import contextlib
import os
import shutil
import uuid
from collections.abc import Iterator
from pathlib import Path

from temporalio import activity
from temporalio.client import Client
from temporalio.contrib.opentelemetry import TracingInterceptor
from temporalio.worker import Worker

from ..lake.nessie import Nessie
from ..telemetry import OTLP, tracing

TEMPORAL = os.environ.get("TEMPORAL_ADDRESS", "127.0.0.1:7233")
NESSIE = os.environ.get("NESSIE_URL", "http://127.0.0.1:19120")
PIPELINE_REPO = Path(os.environ.get("PIPELINE_REPO", Path.home() / ".local/share/countersign/pipeline.git"))


def nessie() -> Nessie:
    return Nessie(NESSIE)


@contextlib.contextmanager
def room(kind: str) -> Iterator[Path]:
    """A fresh folder, gone afterwards. Under the home folder, because Colima shares only that with containers."""
    path = Path.home() / ".cache" / "countersign" / kind / uuid.uuid4().hex
    path.mkdir(parents=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


async def while_alive(work):
    """Await `work` and keep telling Temporal that this worker lives, so a dead one is noticed within a minute."""
    task = asyncio.ensure_future(work)
    try:
        while not task.done():
            activity.heartbeat()
            await asyncio.wait([task], timeout=10)
        return task.result()
    finally:
        task.cancel()


async def serve(queue: str, activities: list) -> None:
    with tracing(queue):
        client = await Client.connect(TEMPORAL, interceptors=[TracingInterceptor()] if OTLP else [])
        async with Worker(client, task_queue=queue, activities=activities, max_concurrent_activities=1):
            print(f"{queue} worker is ready", flush=True)
            await asyncio.Event().wait()
