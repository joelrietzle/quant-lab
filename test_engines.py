import random
import subprocess
import unittest

from oracle import audit_interval
from replay import run


class Envelopes(unittest.TestCase):
    def test_grid(self):
        r = random.Random(37)
        for _ in range(125):
            q = sorted(r.sample(range(9000, 14000), 2))
            x = r.randrange(9000, 14000)
            a = sorted(r.sample(range(41000, 53000), 2))
            b = sorted(r.sample(range(41000, 53000), 2))
            z = run("envelope", [*q, x, *a, *b])
            audit_interval(q, x, a, b, z)

    def test_malformed(self):
        for inp in [
            [2, 1, 1],
            [1, 2, True],
            [-1, 3, 4],
            [1, 2, "NaN"],
            [1, 2, 3, 1, 2, 3, 4],
        ]:
            with self.assertRaises(subprocess.CalledProcessError):
                run("envelope", inp)

    def test_demo(self):
        from replay import demo

        report = demo()
        self.assertIsNone(report["without_prior_assumption"]["sensitivity"])
        self.assertEqual(
            report["hypothetical_prior_90"]["like_endpoint_bounds"], [-15, -10]
        )
        self.assertEqual(report["independent_range_example"]["direction"], "UNRESOLVED")
        self.assertEqual(report["clock_check"]["early"], ("SYNTHETIC_ONLY", 10))
        self.assertEqual(report["clock_check"]["overlapping_clocks"], "VINTAGE")

    def test_oracle_rejects_tampered_result(self):
        q, x, a, b = [1000, 1100], 1300, [5000, 5200], [5300, 5500]
        result = run("envelope", [*q, x, *a, *b])
        result["delta_m"][0] += 1
        with self.assertRaisesRegex(ValueError, "interval"):
            audit_interval(q, x, a, b, result)
