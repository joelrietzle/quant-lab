use std::io::{self, BufRead};
// Metadata cues only. Amendments cannot create a fresh results observation.
fn cue(form: &str, items: &str) -> &'static str {
    match form {
        "8-K/A" | "6-K/A" | "10-Q/A" | "10-K/A" => "AMENDMENT",
        "6-K" => "FOREIGN_REVIEW",
        "10-Q" | "10-K" => "PERIODIC",
        "8-K" => {
            let tokens: Vec<_> = items.split(',').collect();
            if tokens.iter().any(|t| {
                let a = t.as_bytes();
                a.len() != 4 || a[1] != b'.' || ![a[0], a[2], a[3]].iter().all(u8::is_ascii_digit)
            }) {
                return "ITEM_HOLD";
            }
            if tokens.contains(&"4.02") {
                "RELIABILITY_HOLD"
            } else if tokens.contains(&"2.02") {
                "RESULTS_REVIEW"
            } else if tokens.contains(&"7.01") || tokens.contains(&"8.01") {
                "OTHER_DISCLOSURE"
            } else {
                "OTHER"
            }
        }
        _ => "OTHER",
    }
}
// normalized USD millions, one fiscal year, same document and consolidated basis
fn bound(xs: &[&str]) -> Option<String> {
    let [qy, ay, q, basis, units, rest @ ..] = xs else {
        return None;
    };
    if qy != ay
        || !(2026..=2027).contains(&qy.parse::<u32>().ok()?)
        || !matches!(*q, "1" | "2" | "3")
        || *basis != "TOTAL"
        || *units != "USDm"
    {
        return None;
    }
    let vals = rest
        .iter()
        .map(|x| x.parse::<i64>())
        .collect::<Result<Vec<_>, _>>()
        .ok()?;
    let [ytd, ql, qh, al, ah] = vals[..] else {
        return None;
    };
    if vals.iter().any(|&v| !(0..=10_000_000).contains(&v))
        || (*q == "1") != (ytd == 0)
        || ql == 0
        || ql > qh
        || al > ah
        || al <= ytd + qh
    {
        return None;
    }
    Some(format!("{} {}", al - ytd - qh, ah - ytd - ql))
}
fn main() {
    for line in io::stdin().lock().lines() {
        let l = line.unwrap();
        let xs: Vec<_> = l.split('\t').collect();
        match xs[..] {
            ["F", f, i] => println!("{}", cue(f, i)),
            ["B", ref fields @ ..] => {
                println!("{}", bound(fields).unwrap_or_else(|| "HOLD".into()))
            }
            _ => println!("HOLD"),
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn token() {
        assert_eq!(cue("8-K", "1.01,2.02,9.01"), "RESULTS_REVIEW");
        for s in ["12.02", "2.020", "2.02,", ""] {
            assert_eq!(cue("8-K", s), "ITEM_HOLD");
        }
    }
    #[test]
    fn priorities() {
        assert_eq!(cue("8-K/A", "2.02"), "AMENDMENT");
        assert_eq!(cue("8-K", "4.02,2.02"), "RELIABILITY_HOLD");
        assert_eq!(cue("6-K", "2.02"), "FOREIGN_REVIEW");
    }
    #[test]
    fn remaining() {
        assert_eq!(
            bound(&[
                "2027", "2027", "2", "TOTAL", "USDm", "18517", "18000", "18200", "74800", "75800"
            ])
            .unwrap(),
            "38083 39283"
        );
    }
    #[test]
    fn holds() {
        for (i, v) in [
            (0, "2026"),
            (2, "4"),
            (2, "1"),
            (3, "SUB"),
            (4, "%"),
            (5, "-1"),
            (6, "21"),
            (7, "30"),
            (8, "111"),
            (9, "9999999999999999999"),
        ] {
            let mut f = [
                "2027", "2027", "2", "TOTAL", "USDm", "1", "10", "20", "30", "40",
            ];
            f[i] = v;
            assert!(bound(&f).is_none());
        }
    }
}
