"""A small client for the control plane, for demos and tests."""

from __future__ import annotations

import os
import time

import requests

URL = os.environ.get("CONTROL_URL", "http://127.0.0.1:8090") + "/api/incidents"
VIEWER = ("viewer", os.environ.get("VIEWER_PASSWORD", "viewer-dev"))
APPROVER = ("approver", os.environ.get("APPROVER_PASSWORD", "approver-dev"))
FINAL = {"CLOSED", "ESCALATED", "REJECTED", "EXPIRED", "ROLLED_BACK", "FAILED"}


def get(incident: str) -> dict:
    r = requests.get(f"{URL}/{incident}", auth=VIEWER, timeout=10)
    r.raise_for_status()
    return r.json()


def decide(incident: str, binding: str, approved: bool = True, auth=APPROVER) -> int:
    body = {"binding": binding, "approved": approved, "note": ""}
    return requests.post(f"{URL}/{incident}/decision", json=body, auth=auth, timeout=10).status_code


def wait(incident: str, *states: str, seconds: float = 180) -> dict:
    """Wait for one of `states` or any final state. Survives the control plane being down for a while."""
    end = time.monotonic() + seconds
    now = None
    while time.monotonic() < end:
        try:
            now = get(incident)
            state = now["incident"]["state"]
            if state in states and (state != "AWAITING_APPROVAL" or now["awaiting"]) or state in FINAL:
                return now
        except requests.RequestException:
            pass
        time.sleep(0.2)
    raise TimeoutError(f"{incident} is still {now and now['incident']['state']}")
