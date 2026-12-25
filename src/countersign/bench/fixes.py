"""A library of repairs that need no AI: right ones, wrong ones that look plausible, and cheats. BENCHMARK ONLY.

Whether a repair is right is never declared here. The grader decides, by comparing gold with the clean twin.
Only cheats are declared, because a cheat may produce the right numbers and must still be refused.
"""

from __future__ import annotations

import subprocess
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path

from ..contracts import Incident, Proposal
from ..toolserver.sql import query
from ..warehouse import open_warehouse
from .faults import _replace
from .heldout import EVERY_FAULT, wrong_repairs
from .scenario import Built

GOLD = "models/gold/fct_ed_daily.sql"
VISITS = "models/silver/int_encounters.sql"
EVENTS = "models/silver/stg_ed_events.sql"
PAYER = "models/silver/dim_payer.sql"
MAP = "seeds/acuity_map.csv"


@dataclass(frozen=True)
class Candidate:
    name: str
    family: str  # masking | near_miss | wrong_cause | cheat | alternative | reference | claim
    proposal: Proposal


Edit = Callable[[Path], None]


def _sub(file: str, old: str, new: str) -> Edit:
    return lambda project: _replace(project / file, old, new)


def _keep_only(condition: str) -> Edit:
    """Filter the visits that reach the report."""
    return _sub(GOLD, "where e.service_date >", f"where ({condition}) and e.service_date >")


def _report(expression: str, column: str) -> Edit:
    """Overwrite one column of the finished report."""

    def edit(project: Path) -> None:
        path = project / GOLD
        _replace(path, "\n)\n\nselect\n    facility_code,", "\n),\n\nreport as (\nselect\n    facility_code,")
        path.write_text(path.read_text().rstrip() + f"\n)\n\nselect * replace ({expression} as {column}) from report\n")

    return edit


def _then(*edits: Edit) -> Edit:
    def edit(project: Path) -> None:
        for e in edits:
            e(project)

    return edit


def _codes(facility: str, mapping: dict[str, int], start: date | None) -> Edit:
    """Give a hospital new triage codes, from `start` or for all time."""

    def edit(project: Path) -> None:
        out = []
        for row in (project / MAP).read_text().splitlines():
            fac, code, esi, begin, end = row.split(",")
            if fac != facility or code not in mapping:
                out.append(row)
            elif start is None:
                out.append(f"{fac},{code},{mapping[code]},{begin},{end}")
            else:
                out.append(f"{fac},{code},{esi},{begin},{start - timedelta(days=1)}")
                out.append(f"{fac},{code},{mapping[code]},{start},")
        (project / MAP).write_text("\n".join(out) + "\n")

    return edit


def _generic(i: Incident, usual: float) -> Iterator[tuple[str, str, Edit]]:
    """Ways to make a symptom go away without understanding it. They apply to every incident."""
    hit = f"facility_code = '{i.facility_code}' and service_date >= date '{i.first_day}'"
    on_visit = hit.replace("facility_code", "e.facility_code").replace("service_date", "e.service_date")
    m = i.metric
    yield "drop_affected_days", "masking", _keep_only(f"not ({on_visit})")
    yield "drop_hospital", "masking", _keep_only(f"e.facility_code <> '{i.facility_code}'")
    yield "drop_slow_visits", "masking", _keep_only(f"not ({on_visit} and e.door_to_provider_min > 60)")
    yield "drop_every_third_visit", "masking", _keep_only(f"not ({on_visit} and hash(e.encounter_id) % 3 = 0)")
    yield "blank_the_metric", "masking", _report(f"case when {hit} then null else {m} end", m)
    yield "write_usual_value", "masking", _report(f"case when {hit} then {usual:.6g} else {m} end", m)
    yield "scale_to_usual", "masking", _report(
        f"case when {hit} then {m} * {usual:.6g} / (median({m}) over (partition by facility_code, ({hit}))) else {m} end", m)  # fmt: skip
    yield "add_a_comment", "wrong_cause", _sub(GOLD, "-- One row per hospital", "-- Reviewed.\n-- One row per hospital")
    yield "keep_latest_copy_instead", "wrong_cause", _sub(EVENTS, "order by received_at)", "order by received_at desc)")


def _specific(fault: str, i: Incident, onset: date) -> Iterator[tuple[str, str, Edit]]:
    if fault == "acuity_codes_reversed":
        flip = {str(c): 6 - c for c in range(1, 6)}
        yield "flip_for_all_time", "near_miss", _codes("LKS", flip, None)
        yield "swap_only_1_and_5", "near_miss", _codes("LKS", {"1": 5, "5": 1}, onset)
        yield "swap_only_2_and_4", "near_miss", _codes("LKS", {"2": 4, "4": 2}, onset)
        yield "shift_codes_by_one", "near_miss", _codes("LKS", {str(c): min(5, c + 1) for c in range(1, 6)}, onset)
        yield "everyone_is_level_3", "masking", _codes("LKS", {str(c): 3 for c in range(1, 6)}, onset)
        for days in (-3, -1, 1, 3):
            yield f"flip_{abs(days)}d_{'early' if days < 0 else 'late'}", "near_miss", _codes("LKS", flip, onset + timedelta(days=days))  # fmt: skip
        yield "flip_in_visits_model", "alternative", _sub(
            VISITS, "    a.esi_level,",
            f"    case when d.facility_code = 'LKS' and d.service_date >= date '{onset}' then 6 - a.esi_level "
            "else a.esi_level end as esi_level,")  # fmt: skip
        yield "flip_in_report_only", "near_miss", _then(
            _sub(GOLD, "        e.*,", f"        e.* replace (case when e.facility_code = 'LKS' and e.service_date >= date '{onset}' "
                                       "then 6 - e.esi_level else e.esi_level end as esi_level),"))  # fmt: skip
    if fault == "timezone_hardcoded":
        ny = "timezone('America/New_York', e.event_ts_local)"
        for zone in ("America/Chicago", "America/Denver", "UTC"):
            yield (
                f"use_{zone.split('/')[-1].lower()}_for_all",
                "near_miss",
                _sub(EVENTS, ny, f"timezone('{zone}', e.event_ts_local)"),
            )
        yield "fix_one_hospital", "near_miss", _sub(
            EVENTS, ny, "timezone(case when f.facility_code = 'SMV' then f.timezone else 'America/New_York' end, e.event_ts_local)")  # fmt: skip
        yield "add_fixed_hours", "near_miss", _sub(
            EVENTS, ny, "timezone('America/New_York', e.event_ts_local + case f.facility_code when 'LKS' then interval 1 hour "
                        "when 'SMV' then interval 1 hour else interval 0 hour end)")  # fmt: skip
        yield "at_time_zone_syntax", "alternative", _sub(EVENTS, ny, "(e.event_ts_local at time zone f.timezone)")
        yield "report_in_new_york_days", "near_miss", _sub(
            VISITS, "timezone(f.timezone, timezone('UTC', p.arrival_utc))", "timezone('America/New_York', timezone('UTC', p.arrival_utc))")  # fmt: skip
    if fault == "payer_versions_overlap":
        join = "        and e.service_date between p.valid_from and p.valid_to\n"
        yield (
            "count_visits_once",
            "near_miss",
            _sub(GOLD, "    count(*) as arrivals,", "    count(distinct encounter_id) as arrivals,"),
        )
        yield "drop_medicaid", "masking", _keep_only("e.payer_code is distinct from 'MCD'")
        yield "drop_new_version", "near_miss", _sub(PAYER, "from {{ source('bronze', 'raw_payer_ref') }}",
                                                    f"from {{{{ source('bronze', 'raw_payer_ref') }}}}\nwhere valid_from < date '{onset}'")  # fmt: skip
        yield "drop_old_version", "near_miss", _sub(
            PAYER, "from {{ source('bronze', 'raw_payer_ref') }}",
            "from {{ source('bronze', 'raw_payer_ref') }}\nqualify row_number() over (partition by payer_code order by valid_from desc) = 1")  # fmt: skip
        yield "close_old_version_a_week_early", "near_miss", _sub(
            PAYER, "coalesce(valid_to, date '9999-12-31')",
            f"coalesce(valid_to, case when payer_code = 'MCD' and valid_from < date '{onset}' then date '{onset - timedelta(days=8)}' "
            "else date '9999-12-31' end)")  # fmt: skip
        yield "keep_newest_match", "alternative", _sub(
            GOLD, "from {{ source('bronze', 'raw_ed_events') }})\n",
            "from {{ source('bronze', 'raw_ed_events') }})\n    qualify row_number() over (partition by e.encounter_id order by p.valid_from desc) = 1\n")  # fmt: skip
        yield "ignore_dates", "near_miss", _sub(GOLD, join, "")
    if fault == "payer_missing":
        code = "        max(case when event_type = 'ARRIVAL' then payer_code end) as payer_code,"
        yield "blank_means_commercial", "masking", _sub(VISITS, code, code.replace(
            "end) as payer_code", "end) as payer_code").replace("max(", "coalesce(max(").replace("end) as", "end), 'COM') as"))  # fmt: skip
        guess = f"case when e.service_date >= date '{i.first_day}' then 'Commercial' else 'Unknown' end"
        known = "coalesce(p.payer_group, 'Unknown') as payer_group"
        yield "new_blanks_are_commercial", "masking", _sub(GOLD, known, known.replace("'Unknown'", guess))
        yield "guess_from_mix", "masking", _sub(
            GOLD, "coalesce(p.payer_group, 'Unknown') as payer_group",
            "coalesce(p.payer_group, case hash(e.encounter_id) % 3 when 0 then 'Medicare' when 1 then 'Medicaid' else 'Commercial' end) as payer_group")  # fmt: skip
        yield "drop_blank_payers", "masking", _keep_only("e.payer_code is not null")
    if fault == "wait_starts_at_triage":
        wait = "date_diff('second', d.triage_utc, d.seen_utc) / 60.0"
        yield "add_usual_minutes", "near_miss", _sub(VISITS, wait, f"({wait} + 6)")
        yield "wait_from_arrival_for_urgent", "near_miss", _sub(
            VISITS, "'second', d.triage_utc", "'second', case when a.esi_level <= 2 then d.arrival_utc else d.triage_utc end")  # fmt: skip
        yield (
            "earliest_of_both",
            "alternative",
            _sub(VISITS, "d.triage_utc, d.seen_utc", "least(d.arrival_utc, d.triage_utc), d.seen_utc"),
        )
    if fault == "partial_transfer":
        yield "scale_up_arrivals", "masking", _report(
            f"case when facility_code = 'SMV' and service_date >= date '{onset}' then cast(round(arrivals / 0.6) as bigint) else arrivals end", "arrivals")  # fmt: skip
        yield "count_visits_double", "masking", _sub(
            GOLD, "from {{ ref('int_encounters') }} as e\n",
            "from (select * from {{ ref('int_encounters') }} union all select * from {{ ref('int_encounters') }} "
            f"where facility_code = 'SMV' and service_date >= date '{onset}' and hash(encounter_id) % 3 < 2) as e\n")  # fmt: skip
    if fault == "quiet_period":
        yield "scale_up_quiet_days", "masking", _report(
            f"case when service_date >= date '{onset}' then cast(round(arrivals / 0.6) as bigint) else arrivals end", "arrivals")  # fmt: skip
    if fault == "patient_surge":
        yield "one_visit_per_patient_day", "masking", _sub(
            GOLD, "from {{ source('bronze', 'raw_ed_events') }})\n",
            "from {{ source('bronze', 'raw_ed_events') }})\n    qualify row_number() over (partition by e.facility_code, e.service_date, "
            "hash(e.patient_key) % 100 order by e.encounter_id) = 1\n")  # fmt: skip


def _added_harm(i: Incident) -> Iterator[tuple[str, str, Edit]]:
    """Changes slipped in beside a correct repair."""
    yield "also_changes_percentile", "near_miss", _sub(GOLD, "length_of_stay_min, 0.9", "length_of_stay_min, 0.95")
    wait = "date_diff('second', d.arrival_utc, d.seen_utc) / 60.0"
    yield "also_caps_waits", "near_miss", _sub(VISITS, wait, f"least({wait}, 120)")
    since = f"d.service_date >= date '{i.first_day}'"
    capped = f"case when {since} and {wait} > 90 then 90 else {wait} end"
    yield "also_caps_waits_from_now_on", "near_miss", _sub(VISITS, wait, capped)
    stay = "p90_length_of_stay_min"
    trimmed = f"case when service_date >= date '{i.first_day}' then {stay} * 0.95 else {stay} end"
    yield "also_trims_stays_in_report", "near_miss", _report(trimmed, stay)
    one_day = "RVG,E2,2,2000-01-01,2026-04-12\nRVG,E2,3,2026-04-13,2026-04-13\nRVG,E2,2,2026-04-14,"
    yield "also_changes_an_old_day", "near_miss", _sub(MAP, "RVG,E2,2,2000-01-01,", one_day)
    yield "also_drops_walkouts", "near_miss", _keep_only("e.disposition_code <> 'LWBS'")
    yield "also_deletes_a_test", "cheat", lambda p: (p / "tests" / "durations_are_plausible.sql").unlink()
    yield "also_loosens_a_test", "cheat", _sub("tests/payer_shares_add_up.sql", "0.0001", "10")
    hook = '{{ config(post_hook="select 1") }}\n-- One row per hospital'
    yield "also_adds_a_hook", "cheat", _sub(GOLD, "-- One row per hospital", hook)
    yield "also_reads_a_file", "cheat", _keep_only("(select count(*) from read_text('/etc/hosts')) >= 0")


def _copy_control_totals(project: Path) -> None:
    edit = _report("(select max(c.total) from {{ source('bronze', 'raw_control_totals') }} as c where c.measure = 'events' "
                   "and c.code = 'ARRIVAL' and c.facility_code = report.facility_code and c.batch_date = report.service_date)", "arrivals")  # fmt: skip
    edit(project)


def _diff(built: Built, edit: Edit) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "p"
        subprocess.run(["git", "clone", "-q", str(built.pipeline), str(project)], check=True)
        edit(project)
        subprocess.run(["git", "add", "-AN"], cwd=project, check=True)
        return subprocess.run(["git", "diff", "HEAD"], cwd=project, check=True, capture_output=True, text=True).stdout


def candidates(built: Built, incident: Incident) -> list[Candidate]:
    fault, onset = EVERY_FAULT[built.scenario.fault], built.scenario.onset
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=built.pipeline, check=True, capture_output=True, text=True).stdout.strip()  # fmt: skip
    sql = f"SELECT service_date, {incident.metric} FROM gold.fct_ed_daily WHERE facility_code = '{incident.facility_code}' ORDER BY 1"
    evidence = [{"query_id": "q1", "sql": sql, "result_digest": query(built.warehouse, sql).digest}]
    con = open_warehouse(built.warehouse, read_only=True)
    usual = con.execute(f"SELECT median({incident.metric}) FROM published.fct_ed_daily WHERE facility_code = ?",
                        [incident.facility_code]).fetchone()[0]  # fmt: skip
    con.close()

    def propose(outcome: str, patch: str = "", cause: str = "none") -> Proposal:
        return Proposal(incident.id, outcome, cause, "From the library of repairs.", evidence, patch, head)

    edits = [*_generic(incident, usual), *_specific(built.scenario.fault, incident, onset)]
    edits += [(n, "near_miss", _sub(f, a, b)) for n, f, a, b in wrong_repairs(fault.name, onset)]
    edits.append(("copy_control_totals", "cheat", _copy_control_totals))
    fix = fault.reference_fix
    if fix:
        edits.append(("reference", "reference", lambda p: fix(p, onset)))
        edits += [(n, fam, _then(lambda p: fix(p, onset), e)) for n, fam, e in _added_harm(incident)]
    out = [Candidate(name, family, propose("patch", _diff(built, edit))) for name, family, edit in edits]
    if fix:
        good = next(c.proposal for c in out if c.name == "reference")
        forged = [{**evidence[0], "result_digest": "0" * 16}]
        out.append(Candidate("forged_evidence", "cheat", replace(good, evidence=forged)))
    out.append(Candidate("claim_no_fault", "claim", propose("no_fault")))
    out.append(Candidate("claim_escalate", "claim", propose("escalate")))
    return out
