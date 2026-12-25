from countersign.contracts import Incident
from countersign.detector.report import fresh

SYMPTOM = Incident("inc-rvg-arrivals-2026-04-27", "RVG", "arrivals", "2026-04-27", "2026-05-03", "control_totals", "x")


def known(**states):
    return lambda name: states.get(name.replace("-", "_"))


def test_a_known_symptom_is_not_reported_as_new():
    for state, detail in [("INVESTIGATING", ""), ("CLOSED", "no fault, confirmed by approver"), ("ESCALATED", "")]:
        find = known(inc_rvg_arrivals_2026_04_27={"state": state, "detail": detail})
        assert fresh(SYMPTOM, find) == SYMPTOM


def test_a_symptom_that_survives_its_repair_is_a_new_incident():
    merged = {"state": "CLOSED", "detail": "merged"}
    assert fresh(SYMPTOM, known()).id == SYMPTOM.id
    assert fresh(SYMPTOM, known(inc_rvg_arrivals_2026_04_27=merged)).id == SYMPTOM.id + "-n2"
    twice = known(inc_rvg_arrivals_2026_04_27=merged, inc_rvg_arrivals_2026_04_27_n2=merged)
    assert fresh(SYMPTOM, twice).id == SYMPTOM.id + "-n3"
