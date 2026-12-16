"""No production estimate source enrolled. Exercise timing and revision checks on fixtures only."""

import hashlib
import json
from dataclasses import dataclass


def digest(x):
    return hashlib.sha256(
        json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def coverage(cohort, complete, review):
    if complete is not True:
        return "NO_COVERAGE"
    if cohort == "CONTROL":
        return "CONTROL_ONLY"
    if cohort != "METADATA":
        return "UNQUALIFIED_EVENT"
    if review not in ("UP", "DOWN"):
        return "NO_PRELOCK_REVIEW"
    return "EVIDENCE_REQUIRED"


def pilot(cohort, complete, review):
    # Cannot promote real metadata or historical material into the experiment.
    state = coverage(cohort, complete, review)
    return (
        "NO_AUTHORIZED_CONSENSUS_OR_PROTOCOL" if state == "EVIDENCE_REQUIRED" else state
    )


@dataclass(frozen=True)
class Synthetic:
    publication: int = 1_000_000
    receipt: int = 1_000_020
    review_time: int = 1_000_030
    lock: int = 1_000_040
    period: str = "DEMO/FY27/Q1/2026-09-30"
    basis: str = "REVENUE/GAAP/CONSOLIDATED/USD_MILLION"
    instrument: str = "TEST_ONLY"
    day: str = "TEST_DAY"
    cohort: str = "METADATA"
    review: str = "UP"
    complete: bool = True
    correction: bool = False
    competing: bool = False
    original: bool = True
    uncertainty: int = 2
    event_id: str = "TEST_RELEASE_1"
    result: int = 120


FIELDS = {
    "period",
    "basis",
    "instrument",
    "source",
    "method",
    "low",
    "high",
    "median",
    "count",
    "vintage",
    "received",
    "sealed",
    "expires",
    "revision",
    "prior",
}


def fixture(event, rows, expected_tip, commit):
    # Only for a locked, single-quarter, fictitious issue. No time-of-day inferred from dates.
    if type(event) is not Synthetic or (
        event.instrument,
        event.day,
        event.period,
        event.basis,
        event.event_id,
    ) != (
        "TEST_ONLY",
        "TEST_DAY",
        "DEMO/FY27/Q1/2026-09-30",
        "REVENUE/GAAP/CONSOLIDATED/USD_MILLION",
        "TEST_RELEASE_1",
    ):
        return "NO_REAL_USE"
    e = event
    state = coverage(e.cohort, e.complete, e.review)
    if state != "EVIDENCE_REQUIRED":
        return state
    if e.original is not True or e.correction is not False or e.competing is not False:
        return "EVENT_HOLD"
    if (
        not all(
            type(x) is int and x > 0
            for x in (e.publication, e.receipt, e.review_time, e.lock, e.result)
        )
        or type(e.uncertainty) is not int
        or e.uncertainty < 0
    ):
        return "EVENT_CLOCK"
    u = e.uncertainty
    if not (
        e.publication + u < e.receipt - u
        and e.receipt + u < e.review_time - u
        and e.review_time + u < e.lock
    ):
        return "EVENT_CLOCK"
    if not rows:
        return "NO_ESTIMATE"
    tip = "0" * 64
    last = None
    for i, r in enumerate(rows, 1):
        if type(r) is not dict or set(r) != FIELDS:
            return "FORMAT"
        if r["source"] != "SYNTHETIC" or r["method"] != "FIXED_MEDIAN":
            return "NO_SOURCE"
        if any(r[k] != getattr(e, k) for k in ("instrument", "period", "basis")):
            return "BASIS"
        if not all(
            type(r[k]) is int and r[k] > 0
            for k in (
                "revision",
                "low",
                "median",
                "high",
                "count",
                "received",
                "sealed",
                "vintage",
                "expires",
            )
        ):
            return "FORMAT"
        if not (r["low"] <= r["median"] <= r["high"] and r["count"] >= 2):
            return "COVERAGE"
        if (
            r["revision"] != i
            or r["prior"] != tip
            or last
            and not (last["vintage"] < r["vintage"] and last["sealed"] < r["received"])
        ):
            return "CHAIN"
        if not (
            r["vintage"] <= r["received"] <= r["sealed"]
            and r["sealed"] + u < e.publication - u
            and r["sealed"] < r["expires"]
        ):
            return "VINTAGE"
        last = r
        tip = digest(r)
    if tip != expected_tip:
        return "TIP"
    if e.publication + u >= last["expires"]:
        return "STALE"
    if commit != digest([e.__dict__, tip]):
        return "EVENT_BINDING"
    return ("SYNTHETIC_ONLY", e.result - last["median"])
