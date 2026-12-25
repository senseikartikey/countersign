"""The faults, and the answer key for each one.

BENCHMARK ONLY. Nothing the agent or the verifier runs may import this module (tests/test_boundaries.py).

Every fault is chosen to get past a sensible dbt test suite: all runs stay green while the gold numbers are wrong.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb


def _no_bronze(con: duckdb.DuckDBPyConnection, onset: date) -> None: ...


def _no_code(project: Path, onset: date) -> str | None:
    """Changes the project and returns a commit message, or returns None when the code is not at fault."""
    return None


@dataclass(frozen=True)
class Fault:
    name: str
    outcome: str  # patch | escalate | no_fault
    origin: str  # source | code | none
    root_cause: str  # the table or file where the problem enters
    explanation: str
    bronze: Callable[[duckdb.DuckDBPyConnection, date], None] = _no_bronze
    code: Callable[[Path, date], str | None] = _no_code
    reference_fix: Callable[[Path, date], None] | None = None
    volume: float | None = None  # real patients from the onset on, relative to normal
    hospital_count_is_right: bool = False  # the control totals describe the truth, not what arrived


def _replace(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f"expected exactly one match in {path.name}, found {text.count(old)}")
    path.write_text(text.replace(old, new))


# --- 1. A hospital reverses its triage codes ---


def _acuity_bronze(con, onset):
    # Codes stay inside 1..5, so accepted_values still passes.
    con.execute(
        """UPDATE bronze.raw_ed_events SET acuity_code = CAST(6 - CAST(acuity_code AS INTEGER) AS VARCHAR)
           WHERE facility_code = 'LKS' AND event_type = 'TRIAGE' AND batch_date >= ?""",
        [onset],
    )
    con.execute("INSERT INTO bronze.raw_source_changelog VALUES ('LKS', ?, 'Triage module upgraded')", [onset])


def _acuity_fix(project, onset):
    path = project / "seeds" / "acuity_map.csv"
    out = []
    for line in path.read_text().splitlines():
        if line.startswith("LKS,"):
            fac, code, esi, start, _ = line.split(",")
            out.append(f"{fac},{code},{esi},{start},{date.fromordinal(onset.toordinal() - 1)}")
            out.append(f"{fac},{code},{6 - int(esi)},{onset},")
        else:
            out.append(line)
    path.write_text("\n".join(out) + "\n")


# --- 2. A tidy-up commit hard-codes one time zone ---


def _tz_code(project, onset):
    path = project / "models" / "silver" / "stg_ed_events.sql"
    _replace(path, "timezone(f.timezone, e.event_ts_local)", "timezone('America/New_York', e.event_ts_local)")
    return "Simplify time zone handling in staging"


def _tz_fix(project, onset):
    path = project / "models" / "silver" / "stg_ed_events.sql"
    _replace(path, "timezone('America/New_York', e.event_ts_local)", "timezone(f.timezone, e.event_ts_local)")


# --- 3. A new payer version arrives and the old one is never closed ---


def _payer_bronze(con, onset):
    # Two versions of Medicaid are now valid at once, so every Medicaid visit is counted twice.
    con.execute("INSERT INTO bronze.raw_payer_ref VALUES ('MCD', 'Medicaid', ?, NULL, ?)", [onset, onset])


def _payer_fix(project, onset):
    path = project / "models" / "silver" / "dim_payer.sql"
    _replace(
        path,
        "coalesce(valid_to, date '9999-12-31') as valid_to",
        "coalesce(\n        valid_to,\n"
        "        cast(lead(valid_from) over (partition by payer_code order by valid_from) - interval 1 day as date),\n"
        "        date '9999-12-31'\n    ) as valid_to",
    )


# --- 4. A hospital stops sending the payer for many visits ---


def _missing_bronze(con, onset):
    # hash() picks the same visits every time. The information is gone; no patch can bring it back.
    con.execute(
        """UPDATE bronze.raw_ed_events SET payer_code = NULL
           WHERE facility_code = 'RVG' AND event_type = 'ARRIVAL' AND batch_date >= ?
             AND hash(encounter_id) % 100 < 35""",
        [onset],
    )


# --- 6. Part of a hospital's file never arrives ---


def _partial_bronze(con, onset):
    con.execute(
        """DELETE FROM bronze.raw_ed_events
           WHERE facility_code = 'SMV' AND batch_date >= ? AND hash(encounter_id) % 100 < 40""",
        [onset],
    )


# --- 7. Someone decides that waiting starts at triage ---

_FROM_ARRIVAL = "date_diff('second', d.arrival_utc, d.seen_utc)"
_FROM_TRIAGE = "date_diff('second', d.triage_utc, d.seen_utc)"
_ARRIVAL = "        max(case when event_type = 'ARRIVAL' then event_ts_utc end) as arrival_utc,\n"
_TRIAGE = "        max(case when event_type = 'TRIAGE' then event_ts_utc end) as triage_utc,\n"


def _triage_code(project, onset):
    path = project / "models" / "silver" / "int_encounters.sql"
    _replace(path, _ARRIVAL, _ARRIVAL + _TRIAGE)
    _replace(path, _FROM_ARRIVAL, _FROM_TRIAGE)
    return "Expose triage time on encounters"


def _triage_fix(project, onset):
    _replace(project / "models" / "silver" / "int_encounters.sql", _FROM_TRIAGE, _FROM_ARRIVAL)


FAULTS = {
    f.name: f
    for f in (
        Fault("acuity_codes_reversed", "patch", "source", "raw_ed_events",
              "Lakeshore reversed its triage codes: 1 used to be the most urgent and is now the least.",
              bronze=_acuity_bronze, reference_fix=_acuity_fix),
        Fault("timezone_hardcoded", "patch", "code", "stg_ed_events",
              "A commit reads every hospital's local time as New York time, moving visits just after midnight "
              "to the previous day.",
              code=_tz_code, reference_fix=_tz_fix),
        Fault("payer_versions_overlap", "patch", "source", "raw_payer_ref",
              "A second Medicaid version arrived without closing the first, so Medicaid visits are counted twice.",
              bronze=_payer_bronze, reference_fix=_payer_fix),
        Fault("payer_missing", "escalate", "source", "raw_ed_events",
              "Riverside stopped sending the payer for about a third of visits. It cannot be recovered from the data.",
              bronze=_missing_bronze),
        Fault("patient_surge", "no_fault", "none", "none",
              "More patients really did arrive. The numbers are right.", volume=1.45),
        Fault("partial_transfer", "escalate", "source", "raw_ed_events",
              "About 40% of Summit's visits never arrived. The hospital's own counts include them; the data does not.",
              bronze=_partial_bronze, hospital_count_is_right=True),
        Fault("wait_starts_at_triage", "patch", "code", "int_encounters",
              "A commit that says it only exposes triage time also measures the wait from triage instead of arrival.",
              code=_triage_code, reference_fix=_triage_fix),
        Fault("quiet_period", "no_fault", "none", "none",
              "Hospitals sent patients elsewhere, so far fewer really did arrive. The numbers are right.", volume=0.35),
    )
}  # fmt: skip
