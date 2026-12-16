//! Offline sensitivity only. All figures in whole USD millions as printed.
use std::io::{self, Read};
type Pair = [i64; 2];
#[derive(Debug, Clone, Copy)]
struct Statement {
    quarter: i64,
    sales: i64,
    ytd: i64,
    annual: Pair,
}
#[derive(Debug, PartialEq)]
struct Revision {
    delta: Pair,
    remaining: Pair,
    threshold: Pair,
}
fn valid(v: i64) -> bool {
    (0..=1_000_000_000).contains(&v)
}
fn revision(a: Statement, b: Statement) -> Result<Revision, &'static str> {
    for r in [a, b] {
        if ![r.sales, r.ytd, r.annual[0], r.annual[1]]
            .into_iter()
            .all(valid)
            || r.annual[0] > r.annual[1]
            || r.ytd < r.sales
            || r.annual[0] < r.ytd
            || (r.quarter == 1 && r.ytd != r.sales)
        {
            return Err("inconsistent revenue statement");
        }
    }
    if !(1..=2).contains(&a.quarter) || b.quarter != a.quarter + 1 || b.ytd != a.ytd + b.sales {
        return Err("nonconsecutive or unreconciled YTD");
    }
    let delta = [0, 1].map(|i| b.annual[i] - a.annual[i]);
    Ok(Revision {
        delta,
        remaining: b.annual.map(|v| v - b.ytd),
        threshold: delta.map(|v| b.sales - v),
    })
}
// Hypothetical interval for the old quarter contribution, not an earnings forecast.
// Compare like endpoints under a scenario mapping; separately test all pairings.
fn sensitivity(
    a: Statement,
    b: Statement,
    prior: Option<Pair>,
) -> Result<(Pair, Pair), &'static str> {
    let r = revision(a, b)?;
    let [lo, hi] = prior.ok_or("unknown quarter assumption")?;
    if !valid(lo) || !valid(hi) || lo > hi || hi > a.annual[0] - a.ytd {
        return Err("invalid quarter assumption");
    }
    let [t, u] = r.threshold;
    Ok((
        [lo - t.max(u), hi - t.min(u)],
        [
            r.remaining[0] - (a.annual[1] - a.ytd - lo),
            r.remaining[1] - (a.annual[0] - a.ytd - hi),
        ],
    ))
}
fn main() -> Result<(), &'static str> {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).map_err(|_| "read")?;
    let vs = input
        .split_whitespace()
        .map(|x| x.parse::<i64>())
        .collect::<Result<Vec<_>, _>>()
        .map_err(|_| "integer")?;
    let [q, s, y, l, h, k, t, z, d, e, ref tail @ ..] = vs[..] else {
        return Err("two statements required");
    };
    let a = Statement {
        quarter: q,
        sales: s,
        ytd: y,
        annual: [l, h],
    };
    let b = Statement {
        quarter: k,
        sales: t,
        ytd: z,
        annual: [d, e],
    };
    let r = revision(a, b)?;
    let scenario = match tail {
        [] => "null".to_string(),
        &[lo, hi] => {
            let (paired, unpaired) = sensitivity(a, b, Some([lo, hi]))?;
            format!(
                r#"{{"hypothetical_only":[{lo},{hi}],"like_endpoint_bounds":{paired:?},"any_pair_bounds":{unpaired:?}}}"#
            )
        }
        _ => return Err("optional sensitivity requires two bounds"),
    };
    println!(
        r#"{{"annual_delta":{:?},"new_remaining":{:?},"prior_quarter_break_even":{:?},"sensitivity":{scenario}}}"#,
        r.delta, r.remaining, r.threshold
    );
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    const A: Statement = Statement {
        quarter: 2,
        sales: 80,
        ytd: 180,
        annual: [380, 400],
    };
    const B: Statement = Statement {
        quarter: 3,
        sales: 110,
        ytd: 290,
        annual: [390, 405],
    };
    #[test]
    fn exact() {
        assert_eq!(
            revision(A, B).unwrap(),
            Revision {
                delta: [10, 5],
                remaining: [100, 115],
                threshold: [100, 105]
            }
        );
    }
    #[test]
    fn no_imputation() {
        assert!(sensitivity(A, B, None).is_err());
    }
    #[test]
    fn raise_masks_cut() {
        assert_eq!(sensitivity(A, B, Some([90, 90])).unwrap().0, [-15, -10]);
    }
    #[test]
    fn equal_is_not_up() {
        assert_eq!(sensitivity(A, B, Some([105, 105])).unwrap().0, [0, 5]);
    }
    #[test]
    fn crossing() {
        assert_eq!(sensitivity(A, B, Some([103, 103])).unwrap().0, [-2, 3]);
    }
    #[test]
    fn pairing_matters() {
        assert_eq!(
            sensitivity(A, B, Some([110, 112])).unwrap(),
            ([5, 12], [-10, 27])
        );
    }
    #[test]
    fn disjoint() {
        assert_eq!(sensitivity(A, B, Some([121, 121])).unwrap().1, [1, 36]);
    }
    #[test]
    fn bad_prior() {
        for p in [[-1, 2], [5, 4], [100, 201], [1, i64::MAX]] {
            assert!(sensitivity(A, B, Some(p)).is_err())
        }
    }
    #[test]
    fn bad_statement() {
        for r in [
            Statement { quarter: 4, ..B },
            Statement { sales: 109, ..B },
            Statement {
                annual: [401, 400],
                ..B
            },
            Statement {
                annual: [289, 300],
                ..B
            },
            Statement { ytd: i64::MAX, ..B },
        ] {
            assert!(revision(A, r).is_err());
        }
    }
}
