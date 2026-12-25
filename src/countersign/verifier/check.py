from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Check:
    name: str
    status: str  # pass | fail | unsure | note (for the approver; does not affect the verdict)
    detail: str
