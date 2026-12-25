"""The messages services exchange. The JSON Schemas in contracts/ are the source of truth, for Java as well."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path

import jsonschema

SCHEMAS = Path(__file__).resolve().parents[2] / "contracts"


@cache
def _validator(name: str) -> jsonschema.Draft202012Validator:
    return jsonschema.Draft202012Validator(json.loads((SCHEMAS / f"{name}.schema.json").read_text()))


class _Message:
    SCHEMA = ""

    def __post_init__(self):
        _validator(self.SCHEMA).validate(json.loads(json.dumps(asdict(self))))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict):
        _validator(cls.SCHEMA).validate(data)
        return cls(**data)


@dataclass(frozen=True)
class Incident(_Message):
    SCHEMA = "incident"
    id: str
    facility_code: str
    metric: str
    first_day: str
    last_day: str
    check: str
    summary: str


@dataclass(frozen=True)
class Proposal(_Message):
    SCHEMA = "proposal"
    incident_id: str
    outcome: str
    root_cause: str
    explanation: str
    evidence: list[dict]
    patch: str
    base_commit: str


@dataclass(frozen=True)
class Verdict(_Message):
    SCHEMA = "verdict"
    incident_id: str
    result: str
    checks: list[dict]
    base_commit: str
    patch_sha256: str
    data_sha256: str
    verifier_version: str
