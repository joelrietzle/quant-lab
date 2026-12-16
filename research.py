"""Reconstruct synthetic disclosure evidence as it became available, not as dated."""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

from journal import Store, require
from oracle import audit_interval
from replay import ROOT, build, run

DATA = ROOT / "fixtures" / "disclosures.jsonl"
BASE = {"id", "issuer", "published", "received", "form", "items", "kind"}
EXTRA = {
    "range": {"quarter", "actual", "old", "new"},
    "quarter": {"current", "prior"},
    "notice": set(),
    "amendment": {"prior_id"},
}


def validate(row):
    require(
        isinstance(row, dict)
        and isinstance(row.get("kind"), str)
        and row["kind"] in EXTRA,
        "unknown event",
    )
    require(set(row) == BASE | EXTRA[row["kind"]], "unexpected fields")
    for key in ("id", "issuer", "form", "items"):
        require(
            type(row[key]) is str and re.fullmatch(r"[A-Z0-9.,/-]{1,48}", row[key]),
            "invalid " + key,
        )
    require(
        type(row["published"]) is type(row["received"]) is int
        and 0 <= row["published"] <= row["received"] < 2**63,
        "invalid chronology",
    )
    require(re.fullmatch(r"[A-Z0-9_-]+", row["issuer"]), "invalid issuer")
    if row["kind"] == "amendment":
        require(
            row["form"].endswith("/A") and type(row["prior_id"]) is str, "amendment"
        )
    else:
        require(not row["form"].endswith("/A"), "missing amendment reference")
    if row["kind"] == "range":
        require(
            type(row["actual"]) is int and 0 <= row["actual"] <= 10**9, "invalid actual"
        )
        for field in ("quarter", "old", "new"):
            v = row[field]
            require(
                type(v) is list
                and len(v) == 2
                and all(type(x) is int for x in v)
                and 0 <= v[0] <= v[1] <= 10**9,
                "invalid interval",
            )
    if row["kind"] == "quarter":
        for field in ("current", "prior"):
            v = row[field]
            require(
                type(v) is list and len(v) == 10 and all(type(x) is int for x in v),
                "invalid statement",
            )


def ingest(store, rows):
    with store.batch():
        for row in rows:
            validate(row)
            if row["kind"] == "amendment":
                prior = store.rows.get(row["prior_id"])
                require(
                    prior
                    and prior[1].get("issuer") == row["issuer"]
                    and prior[1]["published"] <= row["published"]
                    and prior[0] < row["received"]
                    and prior[1]["kind"] != "amendment",
                    "unmatched amendment",
                )
            store.add(row["id"], row["received"], row)


def line_engine(name, line):
    output = subprocess.run(
        [build()[name]],
        input=line + "\n",
        text=True,
        capture_output=True,
        timeout=5,
        check=True,
    ).stdout.splitlines()
    require(len(output) == 1, "expected one line from " + name)
    return output[0]


def ranges(r):
    q, actual, old, new = (r[k] for k in ("quarter", "actual", "old", "new"))

    def claim(seq, interval):
        # Same fictional issuer and fiscal basis in both annual statements.
        fields = [
            r["issuer"],
            "SALES",
            "GROUP",
            "GAAP",
            "FY26",
            "USDm",
            "CONSTANT",
            seq,
            *interval,
            "BASE",
            "DISCLOSED",
        ]
        return "|".join(map(str, fields))

    annual = line_engine("claims", claim(1, old) + "|" + claim(2, new))
    z = run("envelope", [*q, actual, *old, *new])
    audit_interval(q, actual, old, new, z)
    return dict(
        annual=annual,
        remaining=z["direction"],
        bounds=z["delta_m"],
        stressed_half_m=z["delta_stress_half_m"],
    )


def quarter(r):
    def statement(key):
        return "GROUP KSEK Q LICENSE_MILESTONE " + " ".join(map(str, r[key]))

    out = line_engine("reconcile", statement("current") + "|" + statement("prior"))
    if out.startswith("HOLD "):
        return {"hold": out}
    fields = out.split()
    require(len(fields) == 11, "unexpected reconciliation")
    return dict(
        reported_bp=int(fields[2]),
        excluding_milestone_bp=int(fields[3]),
        op_direction=fields[6],
        reversal=fields[-1] == "true",
    )


def snapshot(store, cutoff):
    decisions = {}
    for row in store.as_of(cutoff):
        cue = line_engine("filing", "\t".join(["F", row["form"], row["items"]]))
        item = {k: row[k] for k in ("id", "issuer", "received", "published")}
        item.update(cue=cue, delay=row["received"] - row["published"], state="HOLD")
        if cue == "AMENDMENT":
            prior = decisions[row["prior_id"]]
            # Keep the old result for inspection, never count it as current evidence.
            prior.update(state="SUPERSEDED", superseded_by=row["id"])
            item["amends"] = row["prior_id"]
        elif cue == "RESULTS_REVIEW" and row["kind"] in ("range", "quarter"):
            result = ranges(row) if row["kind"] == "range" else quarter(row)
            item.update(result)
            if "hold" not in result:
                item["state"] = "CHECKED"
        decisions[row["id"]] = item
    return {"as_of": cutoff, "events": list(decisions.values())}


def records():
    return [json.loads(s) for s in DATA.read_text().splitlines()]


def replay_at(path, cutoff, html=False):
    rows = records()
    with Store(
        path,
        0 if not path.exists() else max(r["received"] for r in rows),
        create=not path.exists(),
    ) as store:
        ingest(store, rows)
        if html:
            from dashboard import page

            return page([snapshot(store, t) for t in (15, 36, 51, 60)])
        return json.dumps(snapshot(store, cutoff), indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--journal", type=Path, help="optional dedicated synthetic SQLite file"
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--at", type=int, default=60, help="inclusive receipt cutoff in seconds"
    )
    modes.add_argument(
        "--html",
        action="store_true",
        help="write four precomputed snapshots as HTML to stdout",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        print(replay_at(args.journal or Path(tmp) / "demo.sqlite", args.at, args.html))
