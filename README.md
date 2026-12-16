# Quant Lab · point-in-time financial research

**What could an analyst have known at a specific second?** This offline research toolkit separates publication from receipt, checks financial statements and replays corrections without rewriting earlier decisions. It uses Python, SQLite and five Rust command-line tools. All public inputs are fictional.

![Quant Lab replay showing revision intervals, superseded evidence and a receipt-time journal](docs/replay.png)

## Replay a minute of disclosures

Requirements: stable Rust with Cargo (2024 edition) and Python 3.10+ with `sqlite3`. The core demos need no network, API keys, pip packages or third-party Rust crates. Run from the repository root:

```sh
python3 research.py --html > report.html   # open the generated file in a browser
python3 research.py --at 36               # inspect the earlier snapshot as JSON
python3 research.py --at 60               # see the effect of the amendment
```

The interactive report contains four precomputed views. All calculations run locally before the browser opens.

| Cutoff | Evidence available by then |
| --- | --- |
| +15s | **Alder** raised both annual endpoints, but its remaining-year revision still crosses zero. **Birch** has strictly higher bounds. |
| +36s | **Cedar** arrived at +28s despite a +6s publication timestamp. Sales rose 9.09%, but fell 9.09% excluding a milestone. **Dogwood** has a reliability notice that takes priority over its results cue. |
| +51s | A **Birch** amendment puts the original observation under review. Its old result remains visible in gray. Return to +36s to see the unchanged earlier view. |
| +60s | **Elm** has a negative revision even under the rounding sensitivity. |

`CHECKED` means the relevant calculation ran. It does not imply a reliable forecast, a market surprise or an investment recommendation. The input is [six structured events](fixtures/disclosures.jsonl), not a natural-language document parser.

### How the replay works

- [Python orchestrator](research.py) checks event identity, schema, chronology and amendment references. Snapshots filter by **receipt ≤ cutoff**, never by a filing date alone.
- [SQLite journal](journal.py) rejects changed duplicates, clock reversals and edits. It verifies a hash chain and a separate tip file on reopen. Failed ingestion rolls back both SQLite and the live view.
- Rust [filing cues](src/bin/filing.rs) distinguish results, amendments and reliability notices. [Claim comparison](src/bin/claims.rs) checks that the two ranges refer to the same basis. [Quarter reconciliation](src/bin/reconcile.rs) checks that components sum to the statement total before calculating changes in basis points.
- [Interval arithmetic](src/bin/envelope.rs) and [revision analysis](src/bin/revision.rs) quantify which directions can actually be supported. The [Python oracle](oracle.py) checks endpoint combinations separately.

To persist the demonstration, pass `--journal demo.sqlite` on successive runs. It stores the complete synthetic stream; `--at` controls only the reported view. Otherwise each invocation uses a temporary database. This is a **single-writer** research example. Keep the `.sqlite` and `.sqlite.anchor` together. They are separate writes: an interruption can leave an inconsistent pair, which the reader rejects. A local digest is not a trusted external clock or a defense against replacing both files.

## Run the examples

```sh
python3 replay.py             # builds both Rust tools offline and prints JSON
cargo test --locked --offline
python3 -m unittest -v
```

**A company raises its annual revenue guidance. Does it expect stronger sales for the rest of the year?** A strong quarter can explain the entire increase.

## 1. A higher annual forecast can hide a weaker quarter

Amounts below are fictional USD millions. After Q2, revenue to date is 180 and the annual range is 380–400. After Q3, revenue to date is 290 and the annual range is 390–405.

| Question | Answer |
| --- | --- |
| How did the annual endpoints change? | +10 and +5 |
| What is the new Q4 range? | 390–405 minus 290 = **100–115** |
| What did the earlier forecast imply for Q4 alone? | Unknown without the earlier assumption for Q3. |
| Suppose the earlier forecast assumed 90 for Q3. | The old Q4 range would be **110–130**. |

Matching low to low and high to high gives a decline of 10 and 15. But if scenarios need not match, the change could be anywhere from **−30 to +5**. The tool reports both and leaves the sensitivity `null` if the assumed quarter is missing.

```sh
# Each statement: quarter, quarterly sales, year-to-date sales, annual low, annual high.
# The final two integers are optional bounds for the old Q3 assumption.
echo '2 80 180 380 400  3 110 290 390 405  90 90' | cargo run -q --offline --locked --bin revision
```

[Revision engine](src/bin/revision.rs) · rejects nonconsecutive quarters, mismatched year-to-date amounts and impossible ranges.

## 2. How sensitive is the conclusion to rounding?

```sh
# Q1 guide low/high, Q1 actual, old annual low/high, new annual low/high
echo '1000 1100 1300 5000 5200 5300 5500' | cargo run -q --offline --locked --bin envelope
```

The [interval engine](src/bin/envelope.rs) computes old remaining revenue of 3,900–4,200 and new remaining revenue of 4,000–4,200. The change spans −200 to +300, so the direction is **UNRESOLVED**. A separate sensitivity widens guidance endpoints by 50 and the reported actual by 0.5. Fields ending in `_half_m` are integer half-millions; divide by two to read millions. These are scenario bounds, not confidence intervals.

[Python cross-check](oracle.py) · instead of subtracting ranges, it enumerates combinations of old, new, quarter and actual endpoints. [Tests](test_engines.py) run 125 seeded comparisons and verify that a deliberately altered result is caught.

## 3. Was the estimate available in time?

The [timing check](eligibility.py) requires a matching period, units, instrument and revision chain. With ±2 seconds of clock uncertainty at both ends, a five-second lead establishes strict ordering. A four-second lead does not: the boundaries touch. See `clock_check` in the replay and [negative tests](test_evidence.py) for expired, reordered and incomplete evidence.

The fixture hashes detect changes against an expected digest. They cannot establish an external timestamp, data license, or market expectation. The synthetic timing exercise is separate from the two financial examples.

## Verification and next experiment

[Replay tests](test_journal.py) cover duplicate ingestion, batch rollback, backdated arrivals, broken chains, stale anchors and superseded results. To run the optional browser smoke test, first generate `report.html`, then install Playwright locally (`npm install --no-save --package-lock=false playwright` and `npx playwright install chromium`) and run `node browser.cjs`. It checks all four cutoffs and viewport overflow at four widths.

Next: compare two plausible treatments of a restatement that changes the fiscal basis. The current example holds the amended observation for review. A follow-up should explain whether the revised series can be compared at all, while preserving the original snapshot.
