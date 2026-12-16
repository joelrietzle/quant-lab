"""Independent endpoint enumeration: check the Rust results, including the stress sign."""

import itertools


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit_interval(q, x, old, new, z):
    # Independent exhaustive enumeration, including asymmetric endpoint and rounding choices.
    for scale, spread, field in [(1, 0, "delta_m"), (2, 1, "delta_stress_half_m")]:

        def ends(v):
            return (v[0] * scale - spread * 100, v[1] * scale + spread * 100)

        diffs = [
            n - o + t - actual
            for n, o, t, actual in itertools.product(
                ends(new), ends(old), ends(q), (scale * x - spread, scale * x + spread)
            )
        ]
        require([min(diffs), max(diffs)] == z[field], "interval")
    require(
        z["direction"]
        == (
            "HIGHER" if min(diffs) > 0 else "LOWER" if max(diffs) < 0 else "UNRESOLVED"
        ),
        "stress sign",
    )
