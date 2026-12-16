//! Compare individual management ranges only. No prices, consensus or trading API.
use std::io::{self, BufRead};
#[derive(Clone, Copy)]
struct Claim<'a> {
    // issuer, metric, scope, accounting, period, unit, FX basis
    key: [&'a str; 7],
    day: u32,
    low: i64,
    high: i64,
    language: &'a str,
    status: &'a str,
}
fn parse<'a>(f: &[&'a str]) -> Option<Claim<'a>> {
    if f.len() != 12
        || f.iter().any(|s| {
            s.is_empty()
                || s.len() > 96
                || !s
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || b"_-".contains(&c))
        })
    {
        return None;
    }
    let p = Claim {
        key: f[..7].try_into().ok()?,
        day: f[7].parse().ok()?,
        low: f[8].parse().ok()?,
        high: f[9].parse().ok()?,
        language: f[10],
        status: f[11],
    };
    (p.day > 0 && p.low <= p.high && matches!(p.status, "DISCLOSED" | "WITHDRAWN" | "CORRECTED"))
        .then_some(p)
}
fn compare(a: Claim, b: Claim) -> &'static str {
    if a.day >= b.day {
        return "ORDER_HOLD";
    }
    if a.key[..6] != b.key[..6] || a.key[..6].contains(&"UNKNOWN") {
        return "MISMATCH";
    }
    if b.status == "WITHDRAWN" {
        return "WITHDRAWN";
    }
    if a.status != "DISCLOSED" || b.status != "DISCLOSED" {
        return "REVIEW";
    }
    if a.key[6] != b.key[6] || a.key[6] == "UNKNOWN" {
        return "BASIS_HOLD";
    }
    match (b.low.cmp(&a.low), b.high.cmp(&a.high)) {
        (std::cmp::Ordering::Equal, std::cmp::Ordering::Equal) => {
            if a.language == b.language {
                "REPEATED_RANGE"
            } else {
                "WORDING_ONLY"
            }
        }
        (std::cmp::Ordering::Greater, std::cmp::Ordering::Greater) => "BOTH_UP",
        (std::cmp::Ordering::Less, std::cmp::Ordering::Less) => "BOTH_DOWN",
        _ => "RESHAPED",
    }
}
fn evaluate(s: &str) -> Option<&'static str> {
    let f: Vec<_> = s.split('|').collect();
    if f.len() != 24 {
        return None;
    }
    Some(compare(parse(&f[..12])?, parse(&f[12..])?))
}
fn main() {
    for row in io::stdin().lock().lines() {
        let r = row.expect("input");
        println!("{}", evaluate(&r).unwrap_or("HOLD"));
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn x() -> Claim<'static> {
        parse(&[
            "DEMO",
            "EPS",
            "GROUP",
            "GAAP",
            "FY26",
            "CENTS",
            "AS_ISSUED",
            "1",
            "-375",
            "-340",
            "BASE",
            "DISCLOSED",
        ])
        .unwrap()
    }
    #[test]
    fn losses() {
        assert_eq!(
            compare(
                x(),
                Claim {
                    day: 2,
                    low: -440,
                    high: -405,
                    ..x()
                }
            ),
            "BOTH_DOWN"
        )
    }
    #[test]
    fn cross_zero() {
        assert_eq!(
            compare(
                x(),
                Claim {
                    day: 2,
                    low: 20,
                    high: 55,
                    ..x()
                }
            ),
            "BOTH_UP"
        )
    }
    #[test]
    fn wording() {
        assert_eq!(
            compare(
                x(),
                Claim {
                    day: 2,
                    language: "UPPER",
                    ..x()
                }
            ),
            "WORDING_ONLY"
        )
    }
    #[test]
    fn same() {
        assert_eq!(compare(x(), Claim { day: 2, ..x() }), "REPEATED_RANGE")
    }
    #[test]
    fn changed_basis() {
        for i in 0..7 {
            let mut b = Claim { day: 2, ..x() };
            b.key[i] = "OTHER";
            assert_eq!(
                compare(x(), b),
                if i == 6 { "BASIS_HOLD" } else { "MISMATCH" }
            )
        }
    }
    #[test]
    fn halt() {
        for status in ["WITHDRAWN", "CORRECTED"] {
            let b = Claim {
                day: 2,
                status,
                ..x()
            };
            assert_eq!(
                compare(x(), b),
                if status == "CORRECTED" {
                    "REVIEW"
                } else {
                    "WITHDRAWN"
                }
            );
            assert_eq!(compare(b, Claim { day: 3, ..x() }), "REVIEW")
        }
    }
    #[test]
    fn mixed() {
        for (low, high) in [(-390, -335), (-375, -330), (-370, -345)] {
            assert_eq!(
                compare(
                    x(),
                    Claim {
                        day: 2,
                        low,
                        high,
                        ..x()
                    }
                ),
                "RESHAPED"
            )
        }
    }
    #[test]
    fn ordering() {
        assert_eq!(compare(x(), x()), "ORDER_HOLD")
    }
    #[test]
    fn malformed() {
        assert!(evaluate("abc").is_none());
        assert!(
            parse(&[
                "a",
                "b",
                "c",
                "d",
                "e",
                "f",
                "g",
                "2",
                "9",
                "1",
                "x",
                "DISCLOSED"
            ])
            .is_none()
        )
    }
}
