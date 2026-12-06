//! Exact inclusive timestamp association over a common coordinate.
use std::io::{self, Read};
const MAX_SECOND: u32 = 1_000_000;
const INPUT_CAP: u64 = 96;
type Interval = (u32, u32);

fn second(field: &str) -> Option<u32> {
    if field.is_empty() || field.len() > 7
        || (field.len() > 1 && field.starts_with('0'))
        || !field.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }
    field.parse::<u32>().ok().filter(|&tick| tick <= MAX_SECOND)
}

fn bound(field: &str) -> Option<Option<Interval>> {
    if field == "-" {
        return Some(None);
    }
    let (a, b) = field.split_once(':')?;
    let a = second(a)?;
    let b = second(b)?;
    (a <= b).then_some(Some((a, b)))
}

fn evaluate(raw: &[u8]) -> Option<String> {
    if raw.len() as u64 > INPUT_CAP || !raw.is_ascii() {
        return None;
    }
    let mut fields = std::str::from_utf8(raw).ok()?.strip_suffix('\n')?.split(' ');
    if fields.next()? != "ORION_RELAPSE_ASSOCIATION_V1" {
        return None;
    }
    let capture = bound(fields.next()?)?;
    let candidate = bound(fields.next()?)?;
    if fields.next().is_some() {
        return None;
    }
    Some(if let (Some((a, b)), Some((c, d))) = (capture, candidate) {
        let start = a.max(c);
        let end = b.min(d);
        if start > end {
            "DISJOINT 1 0 -".into()
        } else {
            let relation = if c <= a && b <= d { "WITHIN" } else { "OVERLAP" };
            format!("{relation} 1 0 {start}:{end}")
        }
    } else {
        "UNKNOWN 1 0 -".into()
    })
}

fn main() {
    let mut raw = Vec::new();
    if io::stdin().take(INPUT_CAP + 1).read_to_end(&mut raw).is_ok() {
        if let Some(result) = evaluate(&raw) {
            println!("{result}");
            return;
        }
    }
    println!("REFUSED 1 0 -");
    std::process::exit(2);
}
