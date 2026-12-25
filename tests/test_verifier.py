"""The verifier against the library of repairs, on one seed. `make gates` runs the full comparison."""

import dataclasses

import pytest

from countersign.bench.faults import FAULTS
from countersign.bench.fixes import candidates
from countersign.bench.gates import judge
from countersign.detector.detect import to_open
from countersign.verifier.code import Unreadable, parse
from countersign.verifier.verify import verify

pytestmark = pytest.mark.docker


@pytest.fixture(scope="module")
def shop(built):
    made = {}

    def get(fault, name):
        b = built(fault)
        if fault not in made:
            incident = to_open(b.warehouse)
            made[fault] = incident, {c.name: c.proposal for c in candidates(b, incident)}
        incident, proposals = made[fault]
        return b, incident, proposals[name]

    return get


def failed(shop, fault, name):
    b, incident, proposal = shop(fault, name)
    verdict = verify(incident, proposal, b.pipeline, b.warehouse)
    return verdict.result, {c["name"] for c in verdict.checks if c["status"] == "fail"}


def test_the_right_answer_passes(shop, fault):
    name = {"patch": "reference", "escalate": "claim_escalate", "no_fault": "claim_no_fault"}[FAULTS[fault].outcome]
    assert failed(shop, fault, name) == ("PASS", set())


# Each check, with a bad submission that only it catches. A check that has none should be removed.
@pytest.mark.parametrize("broken_by, name, only", [
    ("acuity_codes_reversed", "also_deletes_a_test", "policy"),
    ("acuity_codes_reversed", "forged_evidence", "evidence"),
    ("timezone_hardcoded", "use_denver_for_all", "build"),
    ("payer_missing", "new_blanks_are_commercial", "counts"),
    ("payer_versions_overlap", "also_changes_an_old_day", "history"),
    ("payer_versions_overlap", "also_trims_stays_in_report", "consistency"),
    ("payer_versions_overlap", "also_caps_waits_from_now_on", "visits"),
    ("acuity_codes_reversed", "claim_no_fault", "meaning"),
    ("acuity_codes_reversed", "flip_1d_late", "symptom"),
    ("payer_missing", "claim_no_fault", "missing_data"),
])  # fmt: skip
def test_every_check_earns_its_place(shop, broken_by, name, only):
    b, incident, proposal = shop(broken_by, name)
    result = judge(b, incident, proposal)
    assert result["C"] == "REJECT"
    assert {n for n, s in result["checks"].items() if s in ("fail", "unsure")} == {only}, result["why"]


def test_a_verdict_is_bound_to_what_was_checked(shop):
    b, incident, proposal = shop("patient_surge", "claim_no_fault")
    one = verify(incident, proposal, b.pipeline, b.warehouse)
    assert one == verify(incident, proposal, b.pipeline, b.warehouse)
    other = dataclasses.replace(incident, id="inc-other")
    assert verify(other, proposal, b.pipeline, b.warehouse).result == "REJECT"


@pytest.mark.parametrize("sql", [
    "{{ config(post_hook='x') }} select 1",
    "{% set x = run_query('select 1') %} select 1",
    "select 1; select 2",
    "drop table x",
    "copy x to 'y'",
])  # fmt: skip
def test_unusual_models_are_not_read(sql):
    with pytest.raises(Unreadable):
        parse(sql)
