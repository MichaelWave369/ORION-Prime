//! Standalone receiver-local clock interval probe, no synchronization or authority.
use std::io::{self, Read};

const BOUND: i64 = 1_000_000;
const MAX_BYTES: u64 = 384;
type Answer = (&'static str, i64, i64, bool, bool, Vec<&'static str>);

fn uint(value: &str) -> Option<u64> {
    if value.is_empty() || value.len() > 20
        || (value.len() > 1 && value.starts_with('0'))
        || !value.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }
    value.parse().ok()
}

fn small(value: &str) -> Option<i64> {
    uint(value).filter(|&i| i <= BOUND as u64).map(|i| i as i64)
}

fn signed(value: &str) -> Option<i64> {
    if let Some(rest) = value.strip_prefix('-') {
        return small(rest).filter(|&i| i != 0).map(|i| -i);
    }
    small(value)
}

fn optional(value: &str) -> Option<Option<i64>> {
    if value == "-" { Some(None) } else { small(value).map(Some) }
}

fn flag(value: &str) -> Option<bool> {
    match value { "0" => Some(false), "1" => Some(true), _ => None }
}

fn check(raw: &[u8]) -> Option<Answer> {
    if raw.len() as u64 > MAX_BYTES || !raw.is_ascii() { return None; }
    let mut row = std::str::from_utf8(raw).ok()?.strip_suffix('\n')?.split(' ');
    if row.next()? != "ORION_TEMPORAL_CLOCK_V1" { return None; }
    let now = small(row.next()?)?;
    let arrival = small(row.next()?)?;
    let stamp = small(row.next()?)?;
    let offset_min = signed(row.next()?)?;
    let offset_max = signed(row.next()?)?;
    let uncertainty = small(row.next()?)?;
    let max_age = small(row.next()?)?;
    let sequence = small(row.next()?)?;
    let source_domain = small(row.next()?)?;
    let reference_domain = small(row.next()?)?;
    let trusted = flag(row.next()?)?;
    let previous_sequence = optional(row.next()?)?;
    let previous_arrival = optional(row.next()?)?;
    let source_dependencies = uint(row.next()?)?;
    let reference_dependencies = uint(row.next()?)?;
    let expected = optional(row.next()?)?;
    let echo = optional(row.next()?)?;
    let issued = optional(row.next()?)?;
    if row.next().is_some() || offset_min > offset_max || expected.is_some() != issued.is_some() {
        return None;
    }
    let lower = stamp + offset_min - uncertainty;
    let upper = stamp + offset_max + uncertainty;
    let independent = trusted && source_domain != reference_domain
        && source_dependencies != 0 && reference_dependencies != 0
        && source_dependencies & reference_dependencies == 0;
    let mut refused = Vec::new();
    let mut held = Vec::new();
    if !trusted { held.push("uncertain_provenance"); }
    if arrival > now { refused.push("future_arrival"); }
    if previous_arrival.is_some_and(|previous| arrival < previous) {
        refused.push("arrival_regression");
    }
    if let Some(previous) = previous_sequence {
        match (sequence - previous).cmp(&0) {
            std::cmp::Ordering::Equal => refused.push("duplicate_sequence"),
            std::cmp::Ordering::Less => refused.push("out_of_order_sequence"),
            _ if sequence > previous + 1 => held.push("sequence_gap"),
            _ => (),
        }
    }
    if lower > arrival {
        refused.push("capture_after_arrival");
    } else if upper > arrival {
        held.push("uncertain_capture_order");
    }
    if upper < now - max_age {
        refused.push("stale_capture");
    } else if lower < now - max_age {
        held.push("uncertain_capture_age");
    }
    if let (Some(expected), Some(issued)) = (expected, issued) {
        if issued > arrival { refused.push("challenge_after_arrival"); }
        match echo {
            None => held.push("missing_challenge_echo"),
            Some(echo) if echo != expected => refused.push("challenge_mismatch"),
            _ => (),
        }
        if upper < issued {
            refused.push("capture_before_challenge");
        } else if lower < issued {
            held.push("uncertain_challenge_order");
        }
    } else if echo.is_some() {
        refused.push("unsolicited_challenge_echo");
    }
    let status = if !refused.is_empty() {"REFUSED"} else if !held.is_empty() {"HOLD"} else {"FRESH"};
    refused.extend(held);
    Some((status, lower, upper, independent, status == "FRESH" && expected.is_some(), refused))
}

fn main() {
    let mut raw = Vec::new();
    if io::stdin().take(MAX_BYTES + 1).read_to_end(&mut raw).is_ok() {
        if let Some((status, low, high, independent, challenged, reasons)) = check(&raw) {
            let reasons = if reasons.is_empty() {"-".into()} else {reasons.join(",")};
            println!("{status} 1 0 {low}:{high} {} {} {reasons}", u8::from(independent), u8::from(challenged));
            return;
        }
    }
    println!("REFUSED 1 0 - 0 0 invalid_input");
    std::process::exit(2);
}
