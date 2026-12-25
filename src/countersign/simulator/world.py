"""A seeded simulator of three fictional emergency departments.

Same config, same rows. That is what makes the "clean twin" possible: the benchmark generates a scenario twice,
with and without a fault, and a repair is correct only if it lands on the twin.

Waiting time depends on how urgent a patient is and how full the department is, so a fault in one column has
believable effects on the others. Nothing here is derived from real patients.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import numpy as np

# Clear of daylight-saving changes, so the only clock problems are the ones we inject.
DEFAULT_START = date(2026, 4, 6)


@dataclass(frozen=True)
class Facility:
    code: str
    name: str
    timezone: str
    beds: int
    arrivals_per_day: float
    acuity_codes: tuple[str, ...]  # what this hospital calls ESI 1..5


FACILITIES = (
    Facility("RVG", "Riverside General", "America/New_York", 42, 120, ("E1", "E2", "E3", "E4", "E5")),
    Facility("LKS", "Lakeshore Medical", "America/Chicago", 32, 90, ("1", "2", "3", "4", "5")),
    Facility("SMV", "Summit Valley", "America/Denver", 22, 60, ("L1", "L2", "L3", "L4", "L5")),
)

# Per ESI level 1..5
ACUITY_MIX = np.array([0.02, 0.17, 0.44, 0.28, 0.09])
MEDIAN_WAIT_MIN = (3, 14, 42, 58, 66)
ADMIT_PROB = (0.88, 0.54, 0.24, 0.05, 0.01)
MEDIAN_CARE_MIN = (240, 215, 170, 95, 60)

# Share of the day's arrivals by local hour: quiet at 4am, busiest from late morning to evening.
HOURLY = np.array([2.6, 2.1, 1.8, 1.6, 1.5, 1.7, 2.3, 3.4, 4.6, 5.5, 6.0, 6.1,
                   5.9, 5.7, 5.6, 5.5, 5.5, 5.6, 5.5, 5.3, 4.9, 4.3, 3.7, 3.1])  # fmt: skip
HOURLY = HOURLY / HOURLY.sum()
WEEKDAY = (1.12, 1.03, 1.00, 0.98, 0.98, 0.94, 0.95)  # Monday first

PAYERS = (("COM", "Commercial"), ("MCR", "Medicare"), ("MCD", "Medicaid"), ("SLF", "Self-pay"))
PAYER_MIX = np.array([0.38, 0.27, 0.28, 0.07])
MISSING_PAYER_RATE = 0.02  # normal background rate; a real feed is never perfect
RESEND_RATE = 0.01  # sources sometimes send the same event twice

CHANGELOG = (
    "Printer queue moved to new server",
    "Registration desk screens replaced",
    "Password policy updated",
    "Nightly backup window moved to 02:30",
    "Training environment refreshed",
    "Interface engine patched, no format changes expected",
)


@dataclass(frozen=True)
class WorldConfig:
    seed: int = 1
    start: date = DEFAULT_START
    days: int = 28
    surge_from_day: int | None = None  # a real increase in patients, not a data fault
    surge_factor: float = 1.45


@dataclass
class World:
    """Bronze rows, as the sources would have sent them."""

    config: WorldConfig
    events: list[tuple] = field(default_factory=list)
    facilities: list[tuple] = field(default_factory=list)
    payers: list[tuple] = field(default_factory=list)
    changelog: list[tuple] = field(default_factory=list)


def _lognormal(rng: np.random.Generator, median: float, sigma: float) -> float:
    return median * math.exp(sigma * rng.standard_normal())


def _encounters(cfg: WorldConfig, fac_index: int, fac: Facility):
    """Yield one dict per visit, in arrival order. All times are local wall-clock."""
    in_dept: list[datetime] = []  # departure times of patients still in the department
    n = 0
    for d in range(cfg.days):
        # One random stream per hospital and day: a change to one day cannot disturb the others.
        rng = np.random.default_rng([cfg.seed, fac_index, d])
        day = cfg.start + timedelta(days=d)
        surging = cfg.surge_from_day is not None and d >= cfg.surge_from_day
        mean = fac.arrivals_per_day * WEEKDAY[day.weekday()] * (cfg.surge_factor if surging else 1.0)
        count = int(rng.poisson(mean))
        hours = rng.choice(24, size=count, p=HOURLY)
        seconds = rng.integers(0, 3600, size=count)
        for offset in sorted(int(h) * 3600 + int(s) for h, s in zip(hours, seconds, strict=True)):
            arrival = datetime.combine(day, datetime.min.time()) + timedelta(seconds=offset)
            while in_dept and in_dept[0] <= arrival:
                heapq.heappop(in_dept)
            crowding = len(in_dept) / fac.beds
            n += 1
            esi = int(rng.choice(5, p=ACUITY_MIX))
            triage = arrival + timedelta(minutes=_lognormal(rng, 6, 0.4))
            # The most urgent patients are seen straight away however busy it is.
            pressure = 1.0 if esi == 0 else 0.55 + 0.9 * crowding
            wait = _lognormal(rng, MEDIAN_WAIT_MIN[esi], 0.45) * pressure
            leaves = esi >= 2 and rng.random() < min(0.35, 0.0006 * wait)
            enc = {
                "encounter_id": f"{fac.code}-{cfg.seed:04d}-{n:06d}",
                "patient_key": f"P{int(rng.integers(0, 10**8)):08d}",
                "esi": esi,
                "payer": None if rng.random() < MISSING_PAYER_RATE else PAYERS[int(rng.choice(4, p=PAYER_MIX))][0],
                "arrival": arrival,
                "triage": triage,
            }
            if leaves:
                enc["departure"] = triage + timedelta(minutes=wait * 0.8)
                enc["disposition"] = "LWBS"
            else:
                enc["seen"] = triage + timedelta(minutes=wait)
                care = _lognormal(rng, MEDIAN_CARE_MIN[esi], 0.35)
                enc["disposition"] = "ADMIT" if rng.random() < ADMIT_PROB[esi] else "HOME"
                enc["decided"] = enc["seen"] + timedelta(minutes=care)
                boarding = _lognormal(rng, 95, 0.6) if enc["disposition"] == "ADMIT" else _lognormal(rng, 12, 0.4)
                enc["departure"] = enc["decided"] + timedelta(minutes=boarding)
            heapq.heappush(in_dept, enc["departure"])
            yield enc


def _events(cfg: WorldConfig, fac_index: int, fac: Facility):
    rng = np.random.default_rng([cfg.seed, 1000 + fac_index])
    for enc in _encounters(cfg, fac_index, fac):
        steps = [("ARRIVAL", enc["arrival"]), ("TRIAGE", enc["triage"])]
        if "seen" in enc:
            steps += [("PROVIDER_SEEN", enc["seen"]), ("DISPOSITION", enc["decided"])]
        steps.append(("DEPARTURE", enc["departure"]))
        for k, (kind, ts) in enumerate(steps):
            ts = ts.replace(microsecond=0)
            row = (
                f"{enc['encounter_id']}-{k}",
                fac.code,
                enc["encounter_id"],
                enc["patient_key"],
                kind,
                ts,
                fac.acuity_codes[enc["esi"]] if kind == "TRIAGE" else None,
                enc["payer"] if kind == "ARRIVAL" else None,
                enc["disposition"] if kind == "DEPARTURE" else None,
                enc["arrival"].date(),  # the batch a visit belongs to: its local arrival date
                ts + timedelta(minutes=5),
            )
            yield row
            if rng.random() < RESEND_RATE:
                yield (*row[:-1], ts + timedelta(minutes=65))


def simulate(cfg: WorldConfig) -> World:
    w = World(cfg)
    for i, fac in enumerate(FACILITIES):
        w.events.extend(_events(cfg, i, fac))
        w.facilities.append((fac.code, fac.name, fac.timezone, fac.beds))
    # Every payer has one version, open-ended, from before the data starts.
    opened = cfg.start - timedelta(days=365)
    w.payers = [(code, group, opened, None, opened) for code, group in PAYERS]
    rng = np.random.default_rng([cfg.seed, 2000])
    for d in range(0, cfg.days, 3):
        fac = FACILITIES[int(rng.integers(0, 3))]
        w.changelog.append((fac.code, cfg.start + timedelta(days=d), CHANGELOG[int(rng.integers(0, len(CHANGELOG)))]))
    return w
