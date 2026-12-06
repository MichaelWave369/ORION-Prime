//! Exact integer oscillator interval envelope and shared-anchor comparison.
use std::io::{self, Read};
const MAX_SECOND: i64 = 1_000_000;
const MAX_PARAMETER: i64 = 1_000_000;
const MAX_STAMP: i64 = 3_000_000;
const INPUT_CAP: u64 = 160;

fn signed(field: &str) -> Option<i64> {
    let digits = field.strip_prefix('-').unwrap_or(field);
    if digits.is_empty() || digits.len() > 7
        || (digits.starts_with('0') && field != "0")
        || !digits.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }
    field.parse().ok()
}

fn ceil(a: i64, d: i64) -> i64 {
    -((-a).div_euclid(d))
}

fn interval(fields: &mut std::str::Split<'_, char>) -> Option<String> {
    let s = signed(fields.next()?)?;
    let a = signed(fields.next()?)?;
    let b = signed(fields.next()?)?;
    let r = signed(fields.next()?)?;
    let q = signed(fields.next()?)?;
    let d = signed(fields.next()?)?;
    let u = signed(fields.next()?)?;
    if fields.next().is_some() || !(0..=MAX_STAMP).contains(&s)
        || !(-MAX_PARAMETER..=MAX_PARAMETER).contains(&a)
        || !(-MAX_PARAMETER..=MAX_PARAMETER).contains(&b) || a > b
        || !(1..=MAX_PARAMETER).contains(&d)
        || !(1-d..=d).contains(&r) || !(1-d..=d).contains(&q) || r > q
        || !(0..=MAX_PARAMETER).contains(&u)
    {
        return None;
    }
    let lower = 0.max(ceil((s - u - b) * d, d + q));
    let upper = MAX_SECOND.min(ceil((s + u - a + 1) * d, d + r) - 1);
    Some(if lower <= upper {
        format!("BOUNDED 1 0 declared_calibration_only {lower}:{upper}")
    } else {
        "REFUSED 1 0 inconsistent_calibration -".into()
    })
}

fn bound(field: &str) -> Option<Option<(i64, i64)>> {
    if field == "-" {
        return Some(None);
    }
    let (a, b) = field.split_once(':')?;
    let a = signed(a)?;
    let b = signed(b)?;
    ((0..=MAX_SECOND).contains(&a) && (a..=MAX_SECOND).contains(&b)).then_some(Some((a, b)))
}

fn pair(fields: &mut std::str::Split<'_, char>) -> Option<String> {
    let left = bound(fields.next()?)?;
    let right = bound(fields.next()?)?;
    if fields.next().is_some() {
        return None;
    }
    Some(if let (Some((a, b)), Some((c, d))) = (left, right) {
        let lower = a.max(c);
        let upper = b.min(d);
        if lower <= upper {
            format!("OVERLAP 1 0 {lower}:{upper}")
        } else {
            "DISJOINT 1 0 -".into()
        }
    } else {
        "UNKNOWN_ANCHOR 1 0 -".into()
    })
}

fn evaluate(raw: &[u8]) -> Option<String> {
    if raw.len() as u64 > INPUT_CAP || !raw.is_ascii() {
        return None;
    }
    let mut fields = std::str::from_utf8(raw).ok()?.strip_suffix('\n')?.split(' ');
    match fields.next()? {
        "ORION_CLOCK_INTERVAL_V1" => interval(&mut fields),
        "ORION_CLOCK_PAIR_V1" => pair(&mut fields),
        _ => None,
    }
}

fn main() {
    let mut raw = Vec::new();
    if io::stdin().take(INPUT_CAP + 1).read_to_end(&mut raw).is_ok() {
        if let Some(result) = evaluate(&raw) {
            println!("{result}");
            return;
        }
    }
    println!("REFUSED 1 0 invalid_input -");
    std::process::exit(2);
}
