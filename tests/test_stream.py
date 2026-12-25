"""What the stream sends must fit the contract, and what it breaks must not."""

import json
from pathlib import Path

import jsonschema
import pytest

from countersign.simulator.bronze import write_bronze
from countersign.simulator.stream import broken, messages
from countersign.simulator.world import WorldConfig, simulate

CONTRACT = json.loads((Path(__file__).parents[1] / "contracts" / "ed_event.schema.json").read_text())


@pytest.fixture(scope="module")
def sent(tmp_path_factory):
    path = tmp_path_factory.mktemp("stream") / "warehouse.duckdb"
    write_bronze(simulate(WorldConfig(seed=7, days=7)), path)
    return messages(path)


def valid(value: bytes) -> bool:
    try:
        jsonschema.validate(json.loads(value), CONTRACT)
    except (jsonschema.ValidationError, json.JSONDecodeError):
        return False
    return True


def test_every_event_a_hospital_sends_fits_the_contract(sent):
    assert len(sent) > 1000
    assert all(valid(value) for _, value in sent)


def test_no_broken_message_fits_it(sent):
    assert not any(valid(value) for _, value in broken(sent, 30, seed=3))
