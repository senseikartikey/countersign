from dataclasses import replace

from countersign.simulator.world import FACILITIES, WorldConfig, simulate

CFG = WorldConfig(seed=7, days=10)


def test_same_seed_same_world():
    a, b = simulate(CFG), simulate(CFG)
    assert (a.events, a.payers, a.changelog) == (b.events, b.payers, b.changelog)


def test_different_seed_different_world():
    assert simulate(CFG).events != simulate(replace(CFG, seed=8)).events


def test_a_surge_leaves_earlier_days_alone():
    def arrivals_before(world, day):
        return [e for e in world.events if e[4] == "ARRIVAL" and (e[9] - CFG.start).days < day]

    calm, surge = simulate(CFG), simulate(replace(CFG, surge_from_day=6))
    before = [e[5] for e in arrivals_before(calm, 6)]
    assert before and before == [e[5] for e in arrivals_before(surge, 6)]
    assert len(surge.events) > len(calm.events)


def test_sources_resend_some_events():
    ids = [e[0] for e in simulate(CFG).events]
    assert 0.005 < 1 - len(set(ids)) / len(ids) < 0.02


def test_urgent_patients_wait_less():
    w = simulate(CFG)
    esi = {(f.code, c): i for f in FACILITIES for i, c in enumerate(f.acuity_codes)}
    level = {e[2]: esi[e[1], e[6]] for e in w.events if e[4] == "TRIAGE"}
    arrived = {e[2]: e[5] for e in w.events if e[4] == "ARRIVAL"}
    waits = {i: [] for i in range(5)}
    for e in w.events:
        if e[4] == "PROVIDER_SEEN":
            waits[level[e[2]]].append((e[5] - arrived[e[2]]).total_seconds())
    medians = [sorted(v)[len(v) // 2] for v in waits.values()]
    assert medians == sorted(medians)
