"""What a rebuild did to the report, for a person to look at. It judges nothing; that is the verifier's work."""

from __future__ import annotations

from pathlib import Path

import duckdb

from .contracts import Incident
from .warehouse import open_warehouse

TABLE = "gold.fct_ed_daily"
KEYS = ("facility_code", "service_date")


def _values(warehouse: Path, incident: Incident) -> dict[str, float | None]:
    con = open_warehouse(warehouse, read_only=True)
    try:
        rows = con.execute(f"SELECT service_date::VARCHAR, {incident.metric}::DOUBLE FROM {TABLE} "
                           "WHERE facility_code = ? ORDER BY 1", [incident.facility_code]).fetchall()  # fmt: skip
    finally:
        con.close()
    return {day: None if v is None else round(v, 4) for day, v in rows}


def _moved(before: Path, after: Path) -> list[dict]:
    """How many days of each number, at each hospital, are different after the rebuild."""
    con = duckdb.connect()
    try:
        con.execute(f"ATTACH '{before}' AS x (READ_ONLY)")
        con.execute(f"ATTACH '{after}' AS y (READ_ONLY)")
        columns = [r[0] for r in con.execute(f"DESCRIBE x.{TABLE}").fetchall() if r[0] not in KEYS]
        out = []
        for c in columns:
            rows = con.execute(
                f"""SELECT facility_code, count(*) FROM x.{TABLE} x FULL JOIN y.{TABLE} y USING ({", ".join(KEYS)})
                    WHERE (x.{c} IS NULL) <> (y.{c} IS NULL) OR abs(x.{c} - y.{c}) > 1e-6 * greatest(1, abs(x.{c}))
                    GROUP BY 1 ORDER BY 1"""
            ).fetchall()
            out += [{"metric": c, "facility": f, "days": n} for f, n in rows]
        return out
    finally:
        con.close()


def changes(incident: Incident, before: Path, after: Path | None = None, truth: Path | None = None) -> dict:
    """The number the incident is about, day by day. `truth` is the clean twin, which only the benchmark has."""
    was = _values(before, incident)
    now = _values(after, incident) if after else {}
    real = _values(truth, incident) if truth else {}
    series = []
    for day in sorted({*was, *now, *real}):
        point = {"day": day, "before": was.get(day)}
        if after:
            point["after"] = now.get(day)
        if truth:
            point["truth"] = real.get(day)
        series.append(point)
    return {"metric": incident.metric, "facility": incident.facility_code, "series": series,
            "moved": _moved(before, after) if after else []}  # fmt: skip
