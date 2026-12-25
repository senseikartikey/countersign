"""Checks that compare the rebuilt report with evidence the pipeline did not produce.

Each function takes an open warehouse. They use bronze, the hospitals' own control totals, and the last published report.
"""

from __future__ import annotations

from math import sqrt

from .check import Check

TOLERANCE = 1e-6
GROUPS = {"Commercial": "commercial_share", "Medicare": "medicare_share", "Medicaid": "medicaid_share",
          "Self-pay": "self_pay_share"}  # fmt: skip


def _examples(rows, n=3) -> str:
    return "; ".join(" ".join(str(v) for v in r) for r in rows[:n]) + (
        f" and {len(rows) - n} more" if len(rows) > n else ""
    )


def check_totals(con) -> Check:
    """Every hospital day must have exactly the arrivals the hospital says it sent."""
    rows = con.execute(
        """WITH reported AS (SELECT facility_code, batch_date AS d, total FROM bronze.raw_control_totals
                             WHERE measure = 'events' AND code = 'ARRIVAL'
                               AND batch_date > (SELECT min(batch_date) FROM bronze.raw_control_totals))
           SELECT coalesce(g.facility_code, r.facility_code), coalesce(g.service_date, r.d)::VARCHAR,
                  'report ' || coalesce(g.arrivals, 0), 'hospital ' || coalesce(r.total, 0)
           FROM gold.fct_ed_daily g FULL JOIN reported r ON g.facility_code = r.facility_code AND g.service_date = r.d
           WHERE coalesce(g.arrivals, 0) <> coalesce(r.total, 0) ORDER BY 1, 2"""
    ).fetchall()
    if rows:
        return Check(
            "totals",
            "fail",
            f"arrivals differ from the hospitals' own counts on {len(rows)} hospital days: {_examples(rows)}",
        )
    return Check("totals", "pass", "arrivals equal the hospitals' own counts on every day")


def check_payers(con) -> Check:
    """Payer shares must follow from the payer codes the hospitals counted, and blanks must stay unknown."""
    cases = " UNION ALL ".join(
        f"SELECT facility_code, service_date AS d, '{g}' AS payer_group, {c} * arrivals AS n FROM gold.fct_ed_daily"
        for g, c in {**GROUPS, "Unknown": "unknown_payer_share"}.items()
    )
    rows = con.execute(
        f"""WITH counted AS (SELECT facility_code, batch_date AS d, code, total FROM bronze.raw_control_totals
                             WHERE measure = 'payer'),
                 grouped AS (  -- the newest version of the payer that had started by that day
                     SELECT c.facility_code, c.d, coalesce(p.payer_group, 'Unknown') AS payer_group, sum(c.total) AS n
                     FROM counted c LEFT JOIN LATERAL (
                         SELECT payer_group FROM bronze.raw_payer_ref r
                         WHERE r.payer_code = c.code AND r.valid_from <= c.d AND (r.valid_to IS NULL OR r.valid_to >= c.d)
                         ORDER BY valid_from DESC LIMIT 1) p ON true
                     GROUP BY ALL),
                 reported AS ({cases})
            SELECT r.facility_code, r.d::VARCHAR, r.payer_group, 'report ' || round(r.n, 1),
                   'hospital ' || coalesce(g.n, 0)
            FROM reported r LEFT JOIN grouped g USING (facility_code, d, payer_group)
            WHERE r.n IS NULL OR abs(r.n - coalesce(g.n, 0)) > 0.01 ORDER BY ALL"""
    ).fetchall()
    if rows:
        return Check(
            "payers",
            "fail",
            f"payer counts do not follow from what the hospitals sent, in {len(rows)} places: {_examples(rows)}",
        )
    return Check("payers", "pass", "payer shares follow from the hospitals' own counts")


def check_history(con) -> Check:
    """Days published before the incident must keep the numbers they were published with."""
    cols = [r[0] for r in con.execute("DESCRIBE published.fct_ed_daily").fetchall()]
    now = [r[0] for r in con.execute("DESCRIBE gold.fct_ed_daily").fetchall()]
    if now != cols:
        return Check(
            "history", "fail", f"the report's columns changed: {', '.join(sorted(set(now) ^ set(cols))) or 'order'}"
        )
    values = [c for c in cols if c not in ("facility_code", "service_date")]
    differs = " OR ".join(
        f"(p.{c} IS NULL) <> (g.{c} IS NULL) OR coalesce(abs(p.{c} - g.{c}) > {TOLERANCE} * greatest(1, abs(p.{c})), false)"
        for c in values
    )
    rows = con.execute(
        f"""SELECT p.facility_code, p.service_date::VARCHAR FROM published.fct_ed_daily p
            LEFT JOIN gold.fct_ed_daily g USING (facility_code, service_date)
            WHERE g.facility_code IS NULL OR {differs} ORDER BY ALL"""
    ).fetchall()
    if rows:
        return Check("history", "fail", f"{len(rows)} hospital days differ from what was published: {_examples(rows)}")
    return Check("history", "pass", "every published day keeps its numbers")


def check_consistency(con) -> Check:
    """One row per visit, and the report must agree with the visits beneath it."""
    visits, distinct, sent = con.execute(
        """SELECT (SELECT count(*) FROM silver.int_encounters), (SELECT count(DISTINCT encounter_id) FROM silver.int_encounters),
                  (SELECT count(DISTINCT encounter_id) FROM bronze.raw_ed_events)"""
    ).fetchone()
    if not visits == distinct == sent:
        return Check(
            "consistency", "fail", f"{sent} visits were sent, but silver has {visits} rows for {distinct} visits"
        )
    rows = con.execute(
        """WITH v AS (SELECT facility_code, service_date, count(*) FILTER (WHERE esi_level <= 2) AS urgent,
                             median(door_to_provider_min) AS wait,
                             median(door_to_provider_min) FILTER (WHERE esi_level <= 2) AS urgent_wait,
                             quantile_cont(length_of_stay_min, 0.9) AS stay,
                             count(*) FILTER (WHERE disposition_code = 'LWBS') / count(*) AS lwbs
                      FROM silver.int_encounters GROUP BY ALL)
           SELECT g.facility_code, g.service_date::VARCHAR FROM gold.fct_ed_daily g
           LEFT JOIN v USING (facility_code, service_date)
           WHERE g.high_acuity_arrivals IS DISTINCT FROM v.urgent
              OR abs(coalesce(g.median_door_to_provider_min, -1) - coalesce(v.wait, -1)) > 1e-6
              OR abs(coalesce(g.high_acuity_door_to_provider_min, -1) - coalesce(v.urgent_wait, -1)) > 1e-6
              OR abs(coalesce(g.p90_length_of_stay_min, -1) - coalesce(v.stay, -1)) > 1e-6
              OR abs(coalesce(g.left_without_being_seen_rate, -1) - coalesce(v.lwbs, -1)) > 1e-6 ORDER BY ALL"""
    ).fetchall()
    if rows:
        return Check(
            "consistency",
            "fail",
            f"the report disagrees with its own visits on {len(rows)} hospital days: {_examples(rows)}",
        )
    return Check("consistency", "pass", "one row per visit, and the report agrees with the visits")


def check_visits(con) -> Check:
    """Times and outcomes of each visit must be what the hospital sent. Local times, so no time zone logic is shared."""
    n, example = con.execute(
        """WITH sent AS (
             SELECT encounter_id, facility_code,
                    min(event_ts_local) FILTER (WHERE event_type = 'ARRIVAL') AS a,
                    min(event_ts_local) FILTER (WHERE event_type = 'PROVIDER_SEEN') AS s,
                    min(event_ts_local) FILTER (WHERE event_type = 'DEPARTURE') AS d,
                    max(disposition_code) FILTER (WHERE event_type = 'DEPARTURE') AS disposition
             FROM bronze.raw_ed_events GROUP BY ALL)
           SELECT count(*), min(encounter_id) FROM silver.int_encounters v JOIN sent USING (encounter_id)
           WHERE v.service_date IS DISTINCT FROM a::DATE OR v.facility_code <> sent.facility_code
              OR v.disposition_code IS DISTINCT FROM disposition
              OR abs(coalesce(v.door_to_provider_min, -1) - coalesce(date_diff('second', a, s) / 60.0, -1)) > 0.01
              OR abs(coalesce(v.length_of_stay_min, -1) - coalesce(date_diff('second', a, d) / 60.0, -1)) > 0.01"""
    ).fetchone()
    if n:
        return Check(
            "visits",
            "fail",
            f"{n} visits have a date, duration or outcome the hospital did not send, such as {example}",
        )
    return Check("visits", "pass", "dates, durations and outcomes match what the hospitals sent")


def check_meaning(con, first_day: str) -> Check:
    """An urgency level must keep its meaning: about as many of its patients admitted as before the incident."""
    rows = con.execute(
        """WITH v AS (SELECT e.facility_code, e.esi_level, e.service_date >= ?::DATE AS after, b.admitted
                      FROM silver.int_encounters e
                      JOIN (SELECT encounter_id, max(disposition_code) = 'ADMIT' AS admitted FROM bronze.raw_ed_events
                            WHERE event_type = 'DEPARTURE' GROUP BY 1) b USING (encounter_id))
           SELECT facility_code, esi_level, count(*) FILTER (NOT after), count(*) FILTER (NOT after AND admitted),
                  count(*) FILTER (after), count(*) FILTER (after AND admitted) FROM v GROUP BY ALL ORDER BY ALL""",
        [first_day],
    ).fetchall()
    worst, compared = None, 0
    for fac, level, n0, k0, n1, k1 in rows:
        if n0 < 30 or n1 < 10:
            continue
        compared += 1
        p = (k0 + k1 + 1) / (n0 + n1 + 2)
        z = abs(k0 / n0 - k1 / n1) / sqrt(p * (1 - p) * (1 / n0 + 1 / n1))
        if worst is None or z > worst[0]:
            worst = (z, fac, level, k0 / n0, k1 / n1)
    if worst and worst[0] > 4.5:
        _, fac, level, before, after = worst
        return Check("meaning", "fail", f"at {fac}, {before:.0%} of level {level} patients were admitted before {first_day} and {after:.0%} since, "
                                        "so the level no longer means the same thing")  # fmt: skip
    if not compared:
        return Check(
            "meaning", "pass", "not applicable: the incident covers all of history, which other checks compare"
        )
    return Check("meaning", "pass", "each urgency level is admitted about as often as before")


def blanks(con, first_day: str) -> list[str]:
    """Fields that a hospital suddenly leaves blank much more often than before."""
    found = []
    for column, event in (("payer_code", "ARRIVAL"), ("acuity_code", "TRIAGE"), ("disposition_code", "DEPARTURE")):
        for fac, before, after in con.execute(
            f"""SELECT facility_code, avg(({column} IS NULL)::INT) FILTER (WHERE batch_date < ?::DATE),
                       avg(({column} IS NULL)::INT) FILTER (WHERE batch_date >= ?::DATE)
                FROM bronze.raw_ed_events WHERE event_type = ? GROUP BY 1 ORDER BY 1""",
            [first_day, first_day, event],
        ).fetchall():
            if before is not None and after is not None and after > before + 0.1:
                found.append(
                    f"{fac} leaves {column} blank for {after:.0%} of visits since {first_day}, up from {before:.0%}"
                )
    return found
