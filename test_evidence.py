import unittest
from dataclasses import replace

import eligibility as g


class TestEvidence(unittest.TestCase):
    def setUp(self):
        self.e = g.Synthetic()
        self.r = dict(
            period=self.e.period,
            basis=self.e.basis,
            instrument=self.e.instrument,
            source="SYNTHETIC",
            method="FIXED_MEDIAN",
            low=95,
            high=120,
            median=110,
            count=4,
            vintage=900000,
            received=910000,
            sealed=910001,
            expires=1100000,
            revision=1,
            prior="0" * 64,
        )
        self.tip = g.digest(self.r)
        self.commit = g.digest([vars(self.e), self.tip])

    def check(self, **kw):
        return g.fixture(self.e, [self.r | kw], self.tip, self.commit)

    def change(self, **kw):
        return g.fixture(replace(self.e, **kw), [self.r], self.tip, self.commit)

    def test_synthetic(self):
        self.assertEqual(self.check(), ("SYNTHETIC_ONLY", 10))

    def test_no_production_path(self):
        self.assertEqual(self.change(instrument="OTHER"), "NO_REAL_USE")
        self.assertEqual(self.change(day="2026-12-16"), "NO_REAL_USE")
        self.assertEqual(
            g.pilot("METADATA", True, "UP"), "NO_AUTHORIZED_CONSENSUS_OR_PROTOCOL"
        )

    def test_wrong_issuer_period_and_units(self):
        for k in ["basis", "period", "instrument"]:
            self.assertEqual(self.check(**{k: "wrong"}), "BASIS")

    def test_date_only(self):
        self.assertEqual(self.check(vintage="2026-11-12"), "FORMAT")

    def test_after(self):
        self.assertEqual(self.check(sealed=1000001), "VINTAGE")

    def test_same_second(self):
        self.assertEqual(self.check(sealed=1000000), "VINTAGE")

    def test_backdate(self):
        self.assertEqual(self.check(received=899999), "VINTAGE")

    def test_clock_uncertainty(self):
        self.assertEqual(self.check(sealed=999996), "VINTAGE")
        self.assertEqual(self.change(review_time=1000039), "EVENT_CLOCK")

    def test_unqualified(self):
        for k in ["method", "source"]:
            self.assertEqual(self.check(**{k: "current"}), "NO_SOURCE")
        self.assertEqual(self.check(expires=1000000), "TIP")

    def test_expired_sealed(self):
        expired = self.r | dict(expires=1000000)
        tip = g.digest(expired)
        self.assertEqual(
            g.fixture(self.e, [expired], tip, g.digest([vars(self.e), tip])), "STALE"
        )

    def test_missing(self):
        self.assertEqual(g.fixture(self.e, [], self.tip, self.commit), "NO_ESTIMATE")

    def test_count(self):
        self.assertEqual(self.check(count=1), "COVERAGE")
        self.assertEqual(self.check(count=True), "FORMAT")
        self.assertEqual(self.check(median=125), "COVERAGE")

    def test_revision(self):
        new = self.r | dict(
            prior=self.tip,
            revision=2,
            vintage=940000,
            received=940100,
            sealed=940110,
            median=101,
        )
        tip = g.digest(new)
        commit = g.digest([vars(self.e), tip])
        for rows, expected in [
            ([self.r, new], ("SYNTHETIC_ONLY", 19)),
            ([self.r], "TIP"),
            ([new], "CHAIN"),
            ([self.r, self.r], "CHAIN"),
            ([new, self.r], "CHAIN"),
        ]:
            self.assertEqual(g.fixture(self.e, rows, tip, commit), expected)

    def test_correction(self):
        for k in [dict(correction=True), dict(original=False), dict(competing=True)]:
            self.assertEqual(self.change(**k), "EVENT_HOLD")

    def test_post_lock(self):
        self.assertEqual(self.change(receipt=1000041), "EVENT_CLOCK")

    def test_control(self):
        self.assertEqual(self.change(cohort="CONTROL"), "CONTROL_ONLY")

    def test_incomplete(self):
        self.assertEqual(self.change(complete=False), "NO_COVERAGE")

    def test_no_review(self):
        self.assertEqual(self.change(review=None), "NO_PRELOCK_REVIEW")

    def test_changed_review(self):
        self.assertEqual(self.change(review="DOWN"), "EVENT_BINDING")

    def test_changed_outcome(self):
        self.assertEqual(self.change(result=121), "EVENT_BINDING")

    def test_sneak_price(self):
        self.assertEqual(self.check(price=1), "FORMAT")
