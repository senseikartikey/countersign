"""Notice that gold looks wrong, and say only what was noticed.

Three checks, strongest evidence first:
  control_totals   gold disagrees with what the hospital says it sent
  history_changed  days that were already published now have different numbers
  level_shift      a metric jumps away from its own recent past and stays there
A level shift can be perfectly real (more patients came in). The detector does not decide that.
"""

from __future__ import annotations

from pathlib import Path
from statistics import median

from ..contracts import Incident
from ..warehouse import open_warehouse

METRICS = (
    "arrivals",
    "high_acuity_arrivals",
    "median_door_to_provider_min",
    "high_acuity_door_to_provider_min",
    "p90_length_of_stay_min",
    "left_without_being_seen_rate",
    "commercial_share",
    "medicare_share",
    "medicaid_share",
    "self_pay_share",
    "unknown_payer_share",
)
BASELINE_DAYS = 14
MIN_RUN = 3  # days in a row, up to and including the latest day
MIN_Z = 4.0
MIN_CHANGE = 0.25  # relative


def _control_totals(con) -> list[Incident]:
    rows = con.execute(
        """SELECT g.facility_code, min(g.service_date)::VARCHAR, max(g.service_date)::VARCHAR, count(*),
                  sum(abs(g.arrivals - c.total))::BIGINT AS off,
                  arg_max((g.service_date::VARCHAR, g.arrivals, c.total), abs(g.arrivals - c.total)) AS worst
           FROM gold.fct_ed_daily g
           JOIN bronze.raw_control_totals c ON c.facility_code = g.facility_code AND c.batch_date = g.service_date
            AND c.measure = 'events' AND c.code = 'ARRIVAL'
           WHERE g.arrivals <> c.total GROUP BY 1 ORDER BY off DESC, 1"""
    ).fetchall()
    found = []
    for fac, first, last, days, _, (day, gold, sent) in rows:
        text = (
            f"At {fac}, arrivals in gold.fct_ed_daily disagree with the hospital's own daily control totals on {days} "
            f"days between {first} and {last}. The other days agree. For example, on {day} gold says {gold} and the "
            f"hospital says {sent}."
        )
        found.append(
            Incident(f"inc-{fac.lower()}-arrivals-{first}", fac, "arrivals", first, last, "control_totals", text)
        )
    return found


def _history_changed(con) -> list[Incident]:
    found = []
    for metric in METRICS:
        rows = con.execute(
            f"""SELECT facility_code, min(service_date)::VARCHAR, max(service_date)::VARCHAR, count(*)
                FROM gold.fct_ed_daily g JOIN published.fct_ed_daily p USING (facility_code, service_date)
                WHERE abs(g.{metric} - p.{metric}) > 1e-6 * greatest(1, abs(p.{metric})) GROUP BY 1 ORDER BY 4 DESC, 1"""
        ).fetchall()
        found += [
            Incident(
                f"inc-{fac.lower()}-{metric.replace('_', '-')}-{first}", fac, metric, first, last, "history_changed",
                f"At {fac}, {metric} changed on {days} days that were already published, "
                f"between {first} and {last}.",
            )
            for fac, first, last, days in rows
        ]  # fmt: skip
    return found


def _level_shifts(con) -> list[Incident]:
    found = []
    facilities = [
        r[0] for r in con.execute("SELECT DISTINCT facility_code FROM gold.fct_ed_daily ORDER BY 1").fetchall()
    ]
    for fac in facilities:
        for metric in METRICS:
            series = con.execute(
                f"SELECT service_date::VARCHAR, {metric} FROM gold.fct_ed_daily "
                "WHERE facility_code = ? ORDER BY service_date", [fac],
            ).fetchall()  # fmt: skip
            hit = _shift([(d, float(v)) for d, v in series if v is not None])
            if hit:
                z, first, last, before, after = hit
                text = f"At {fac}, {metric} moved from about {before:.3g} to about {after:.3g} on {first} and has stayed there."
                found.append((z, Incident(f"inc-{fac.lower()}-{metric.replace('_', '-')}-{first}", fac, metric, first,
                                          last, "level_shift", text)))  # fmt: skip
    return [i for _, i in sorted(found, key=lambda x: -x[0])]


def _usual(base: list[float]) -> tuple[float, float]:
    """The middle of the values and their normal spread, neither of which one odd day can move."""
    centre = median(base)
    return centre, max(1.4826 * median(abs(v - centre) for v in base), 0.03 * abs(centre), 1e-9)


def is_far(value: float, base: list[float]) -> bool:
    centre, spread = _usual(base)
    return abs(value - centre) >= MIN_Z * spread and abs(value - centre) >= MIN_CHANGE * abs(centre)


def _shift(series: list[tuple[str, float]]):
    """Find the longest run of days, ending today, that all sit far from the days before the run."""
    for length in range(len(series) - BASELINE_DAYS, MIN_RUN - 1, -1):
        run = [v for _, v in series[-length:]]
        base = [v for _, v in series[-length - BASELINE_DAYS : -length]]
        centre, spread = _usual(base)
        after = median(run)
        z = abs(after - centre) / spread
        same_side = all((v - centre) * (after - centre) > 0 for v in run)
        first_is_part_of_it = abs(run[0] - centre) > abs(after - centre) / 2
        if z >= MIN_Z and abs(after - centre) >= MIN_CHANGE * abs(centre) and same_side and first_is_part_of_it:
            return z, series[-length][0], series[-1][0], centre, after
    return None


def detect(warehouse: Path) -> list[Incident]:
    con = open_warehouse(warehouse, read_only=True)
    try:
        return _control_totals(con) + _history_changed(con) + _level_shifts(con)
    finally:
        con.close()


def to_open(warehouse: Path) -> Incident | None:
    """The one incident to investigate. Related symptoms usually share a cause, so only the strongest is opened."""
    found = detect(warehouse)
    return found[0] if found else None
