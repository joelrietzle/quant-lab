//! Offline arithmetic only. Inputs in USD millions. Internally use half-million units.
use std::io::{self, Read};
type Range = [i64; 2];
fn check([l, h]: Range) -> bool {
    0 <= l && l <= h && h <= 1_000_000_000
}
fn difference(x: Range, y: Range) -> Range {
    [x[0] - y[1], x[1] - y[0]]
}
fn widen([l, h]: Range, r: i64) -> Range {
    [2 * l - r, 2 * h + r]
}
fn label(d: Range) -> &'static str {
    if d[0] > 0 {
        "HIGHER"
    } else if d[1] < 0 {
        "LOWER"
    } else {
        "UNRESOLVED"
    }
}
fn calculate(v: &[i64]) -> Result<String, &'static str> {
    match *v {
        [q1, q2, x] if check([q1, q2]) && check([x, x]) => {
            let d = difference([x, x], [q1, q2]);
            let s = difference(widen([x, x], 1), widen([q1, q2], 100));
            Ok(format!(
                r#"{{"vs_range_m":{d:?},"vs_stress_half_m":{s:?},"direction":"{}"}}"#,
                label(s)
            ))
        }
        [q1, q2, x, a, b, c, d]
            if check([q1, q2])
                && check([x, x])
                && check([a, b])
                && check([c, d])
                && q2 <= a
                && x <= c =>
        {
            let prior = difference([a, b], [q1, q2]);
            let next = difference([c, d], [x, x]);
            let delta = difference(next, prior);
            // Worst case, no pairing of endpoints; guides ±50m each, reported actual ±0.5m.
            let before = difference(widen([a, b], 100), widen([q1, q2], 100));
            let after = difference(widen([c, d], 100), widen([x, x], 1));
            if before[0] < 0 || after[0] < 0 {
                return Err("negative stress remainder");
            }
            let stressed = difference(after, before);
            let paired = [c - x - a + q1, d - x - b + q2];
            Ok(format!(
                r#"{{"prior_m":{prior:?},"new_m":{next:?},"delta_m":{delta:?},"matched_sensitivity_m":{paired:?},"delta_stress_half_m":{stressed:?},"direction":"{}"}}"#,
                label(stressed)
            ))
        }
        _ => Err("expected valid quarter, actual and optional year endpoints"),
    }
}
fn main() -> Result<(), &'static str> {
    let mut text = String::new();
    io::stdin().read_to_string(&mut text).map_err(|_| "read")?;
    let v = text
        .split_whitespace()
        .map(|t| t.parse())
        .collect::<Result<Vec<i64>, _>>()
        .map_err(|_| "integer")?;
    println!("{}", calculate(&v)?);
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn equality_is_not_strict() {
        for x in [[-1, 0], [0, 1], [0, 0]] {
            assert_eq!(label(x), "UNRESOLVED")
        }
    }
    #[test]
    fn stress_undoes_small_gap() {
        let v = calculate(&[1000, 1100, 1100, 5000, 5100, 5201, 5400]).unwrap();
        assert!(v.contains("UNRESOLVED"));
    }
    #[test]
    fn lower() {
        assert!(
            calculate(&[100, 200, 300, 2000, 2100, 1400, 1500])
                .unwrap()
                .contains("LOWER")
        )
    }
    #[test]
    fn invalid() {
        for a in [
            &[1, 2][..],
            &[3, 2, 4],
            &[1, 2, 3, 1, 2, 3, 4],
            &[1, 2, i64::MAX],
            &[-1, 0, 1],
            &[1, 2, 4, 300, 400, 40, 50],
        ] {
            assert!(calculate(a).is_err());
        }
    }
    #[test]
    fn quarter_only() {
        assert!(
            calculate(&[1000, 1100, 1010])
                .unwrap()
                .contains("UNRESOLVED")
        );
        assert!(calculate(&[1000, 1100, 1200]).unwrap().contains("HIGHER"))
    }
    #[test]
    fn not_like_endpoint() {
        assert_eq!(difference([5000, 5400], [1000, 1100]), [3900, 4400])
    }
}
