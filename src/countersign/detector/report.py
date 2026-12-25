"""Look at main and report the strongest symptom to the control plane. Run after every pipeline run.

python -m countersign.detector.report
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import replace
from pathlib import Path

import requests

from ..contracts import Incident
from ..lake.nessie import Nessie
from ..lake.tables import snapshot
from ..telemetry import headers, span, tracing
from .detect import to_open


def fresh(incident: Incident, find) -> Incident:
    """The same symptom keeps its id, so reporting it twice opens nothing. After a merged repair it should be gone.
    If it is back, the repair did not hold, and that is a new incident. `find` returns a known incident or None.
    """
    n, known = 1, find(incident.id)
    candidate = incident
    while known and known["state"] == "CLOSED" and known["detail"] == "merged":
        n += 1
        candidate = replace(incident, id=f"{incident.id}-n{n}")
        known = find(candidate.id)
    return candidate


def report() -> str:
    """Returns the incident's id, or nothing when the numbers look usual."""
    url = os.environ.get("CONTROL_URL", "http://127.0.0.1:8090")
    login = ("viewer", os.environ.get("VIEWER_PASSWORD", "viewer-dev"))
    with tempfile.TemporaryDirectory() as tmp:
        warehouse = Path(tmp) / "warehouse.duckdb"
        catalog = Nessie(os.environ.get("NESSIE_URL", "http://127.0.0.1:19120"))
        snapshot(catalog, "main", warehouse, ("bronze", "silver", "gold", "published"))
        incident = to_open(warehouse)
    if incident is None:
        return ""

    def find(name: str) -> dict | None:
        r = requests.get(f"{url}/api/incidents/{name}", auth=login, timeout=30)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()["incident"]

    incident = fresh(incident, find)
    r = requests.post(f"{url}/api/incidents", json=incident.to_dict(), auth=login, headers=headers(), timeout=30)
    r.raise_for_status()
    return incident.id


def main() -> None:
    with tracing("detector"), span("look at the report"):
        print(report() or "nothing unusual")


if __name__ == "__main__":
    main()
