//! One consolidated quarter pair; KSEK integers only. Does NOT estimate future EPS.
use std::io::{self, BufRead};
type Result<T> = std::result::Result<T, &'static str>;
#[derive(Debug)]
struct Quarter {
    year: i32,
    q: u8,
    total: i128,
    license: i128,
    op: i128,
    cash: i128,
    product: i128,
    royalty: i128,
}
fn read(line: &str) -> Result<Quarter> {
    let parts: Vec<_> = line.split_ascii_whitespace().collect();
    let [
        "GROUP",
        "KSEK",
        "Q",
        "LICENSE_MILESTONE",
        year,
        q,
        rest @ ..,
    ] = parts.as_slice()
    else {
        return Err("basis");
    };
    let year: i32 = year.parse().map_err(|_| "period")?;
    let q: u8 = q.parse().map_err(|_| "period")?;
    if !(2000..=2100).contains(&year) || !(1..=4).contains(&q) {
        return Err("period");
    }
    // i64 inputs, i128 calculations: all intermediate sums/products are bounded.
    let v = rest
        .iter()
        .map(|x| x.parse::<i64>().map(i128::from).map_err(|_| "integer"))
        .collect::<Result<Vec<_>>>()?;
    let [
        total,
        statement,
        product,
        royalty,
        services,
        license,
        op,
        cash,
    ] = v[..]
    else {
        return Err("columns");
    };
    if total != statement || total != product + royalty + services + license {
        return Err("tie");
    }
    if [product, royalty, services, license].iter().any(|&v| v < 0) || total <= license {
        return Err("unsupported");
    }
    Ok(Quarter {
        year,
        q,
        total,
        license,
        op,
        cash,
        product,
        royalty,
    })
}
fn delta_bp(now: i128, prior: i128) -> i128 {
    let n = (now - prior) * 10000;
    (n + n.signum() * (prior / 2)) / prior
}
fn reconcile(line: &str) -> Result<String> {
    let (c, p) = line.split_once('|').ok_or("missing")?;
    let c = read(c)?;
    let p = read(p)?;
    if c.q != p.q || c.year != p.year + 1 {
        return Err("period");
    }
    let x = c.total - c.license;
    let y = p.total - p.license;
    let low = c.op - p.op - c.license;
    let high = c.op - p.op + p.license;
    let flag = if low > 0 {
        "UP"
    } else if high < 0 {
        "DOWN"
    } else {
        "UNCERTAIN"
    };
    let rev = delta_bp(c.total, p.total);
    let ex = delta_bp(x, y);
    Ok(format!(
        "{x} {y} {rev} {ex} {low} {high} {flag} {} {} {} {}",
        c.cash - p.cash,
        c.product - p.product,
        c.royalty - p.royalty,
        (c.total - p.total).signum() * (x - y).signum() == -1
    ))
}
fn main() {
    for line in io::stdin().lock().lines() {
        match reconcile(&line.expect("input")) {
            Ok(v) => println!("{v}"),
            Err(e) => println!("HOLD {e}"),
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    const ROW: &str = "GROUP KSEK Q LICENSE_MILESTONE 2025 2 120 120 90 10 0 20 30 -1|GROUP KSEK Q LICENSE_MILESTONE 2024 2 110 110 100 10 0 0 10 2";
    #[test]
    fn zero_endpoint_uncertain() {
        assert_eq!(
            reconcile(ROW),
            Ok("100 110 909 -909 0 20 UNCERTAIN -3 -10 0 true".to_owned())
        )
    }
    #[test]
    fn negative_earnings() {
        assert!(
            reconcile(&ROW.replace("30 -1", "-10 2"))
                .unwrap()
                .contains("-40 -20 DOWN")
        )
    }
    #[test]
    fn prior_distortion() {
        assert!(
            reconcile(&ROW.replace("100 10 0 0 10", "40 10 0 60 50"))
                .unwrap()
                .contains("-40 40 UNCERTAIN")
        )
    }
    #[test]
    fn wrong_scope() {
        for (from, to) in [
            ("GROUP", "PARENT"),
            ("KSEK", "USD"),
            ("LICENSE_MILESTONE", "TAX"),
            ("LICENSE_MILESTONE", "IMPAIRMENT"),
            (" Q ", " H1 "),
        ] {
            assert_eq!(reconcile(&ROW.replacen(from, to, 1)), Err("basis"))
        }
    }
    #[test]
    fn wrong_period() {
        for v in ["2023 2", "2024 1", "2025 2"] {
            assert_eq!(reconcile(&ROW.replace("2024 2", v)), Err("period"))
        }
    }
    #[test]
    fn no_partial() {
        for v in ["0 -", "0 0 0", "0 ?", "0 20.0", "0 9223372036854775808"] {
            assert!(reconcile(&ROW.replace("0 20", v)).is_err())
        }
    }
    #[test]
    fn denies_negative_components() {
        assert_eq!(
            reconcile(&ROW.replace("90 10", "101 -1")),
            Err("unsupported")
        )
    }
    #[test]
    fn no_zero_base() {
        assert_eq!(
            reconcile(&ROW.replace("100 10 0 0", "0 0 0 110")),
            Err("unsupported")
        )
    }
    #[test]
    fn require_both_ties() {
        for z in ["120 121", "121 121"] {
            assert_eq!(reconcile(&ROW.replace("120 120", z)), Err("tie"))
        }
    }
    #[test]
    fn rounds_half_away() {
        assert_eq!(delta_bp(19999, 20000), -1);
        assert_eq!(delta_bp(20001, 20000), 1)
    }
    #[test]
    fn tiny_changes() {
        assert_eq!(delta_bp(99999, 100000), 0);
        assert_eq!(delta_bp(1, i64::MAX.into()), -10000)
    }
}
