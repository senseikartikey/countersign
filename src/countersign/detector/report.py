"""Look at main and report the strongest symptom to the control plane. Run after every pipeline run.

python -m countersign.detector.report
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import requests

from ..lake.nessie import Nessie
from ..lake.tables import snapshot
from .detect import to_open


def main() -> None:
    url = os.environ.get("CONTROL_URL", "http://127.0.0.1:8090")
    login = ("viewer", os.environ.get("VIEWER_PASSWORD", "viewer-dev"))
    with tempfile.TemporaryDirectory() as tmp:
        warehouse = Path(tmp) / "warehouse.duckdb"
        catalog = Nessie(os.environ.get("NESSIE_URL", "http://127.0.0.1:19120"))
        snapshot(catalog, "main", warehouse, ("bronze", "silver", "gold", "published"))
        incident = to_open(warehouse)
    if incident is None:
        print("nothing unusual")
        return
    requests.post(f"{url}/api/incidents", json=incident.to_dict(), auth=login, timeout=30).raise_for_status()
    print(incident.id)


if __name__ == "__main__":
    main()
