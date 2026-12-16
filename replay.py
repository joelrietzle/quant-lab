"""Run the interval tools on fixed fictional filings; demonstrate timing checks separately."""

import json
import subprocess
from functools import lru_cache
from pathlib import Path

from eligibility import Synthetic, digest, fixture
from oracle import audit_interval

ROOT = Path(__file__).resolve().parent


@lru_cache(maxsize=1)
def build():
    proc = subprocess.run(
        ["cargo", "build", "--offline", "--locked", "--bins", "--message-format=json"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        check=True,
        timeout=120,
    )
    files = [json.loads(row) for row in proc.stdout.splitlines()]
    return {
        msg["target"]["name"]: msg["executable"]
        for msg in files
        if msg.get("executable")
    }


def run(tool, values):
    result = subprocess.run(
        [build()[tool]],
        input=" ".join(map(str, values)),
        capture_output=True,
        check=True,
        timeout=5,
        text=True,
    )
    return json.loads(result.stdout)


def timing():
    event = Synthetic()
    row = dict(
        period=event.period,
        basis=event.basis,
        instrument=event.instrument,
        source="SYNTHETIC",
        method="FIXED_MEDIAN",
        low=95,
        high=120,
        median=110,
        count=4,
        vintage=900000,
        received=910000,
        expires=1100000,
        revision=1,
        prior="0" * 64,
    )

    def evaluate(sealed):
        version = row | {"sealed": sealed}
        tip = digest(version)
        commit = digest([vars(event), tip])
        return fixture(event, [version], tip, commit)

    return {
        "early": evaluate(event.publication - 5),
        "overlapping_clocks": evaluate(event.publication - 4),
    }


def demo():
    # All amounts in fictional USD millions. No real tickers or vendor inputs.
    two_quarters = [2, 80, 180, 380, 400, 3, 110, 290, 390, 405]
    q, actual, old, new = [1000, 1100], 1300, [5000, 5200], [5300, 5500]
    envelope = run("envelope", [*q, actual, *old, *new])
    audit_interval(q, actual, old, new, envelope)
    return {
        "synthetic": True,
        "without_prior_assumption": run("revision", two_quarters),
        "hypothetical_prior_90": run("revision", two_quarters + [90, 90])[
            "sensitivity"
        ],
        "independent_range_example": envelope,
        "clock_check": timing(),
    }


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2))
