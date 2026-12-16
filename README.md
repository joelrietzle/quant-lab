# Quant Lab · what changed in the forecast?

**A company raises its annual revenue guidance. Does it expect stronger sales for the rest of the year?** A strong quarter can explain the entire increase. This project tests what can be inferred from the reported ranges and what would require an assumption.

This is the standalone disclosure-analysis component of my quantitative research workspace. Rust does interval arithmetic; Python independently checks all endpoint combinations and tests whether evidence arrived before a cutoff. Everything here runs on synthetic data. There are no market feeds, trading strategies, broker integrations or external dependencies.

## Run the examples

Use stable Rust (2024 edition), Cargo and Python 3.10+ from the repository root. No package installation or API keys are needed beyond these tools.

```sh
python3 replay.py             # builds both Rust tools offline and prints JSON
cargo test --locked --offline
python3 -m unittest -v
```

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

## Next experiment

Test restated historical quarters against the original publication timeline. A restatement should update the current view without silently changing what was knowable at an earlier cutoff.
