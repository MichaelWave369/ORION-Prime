//! Isolated, bounded parity probe. No IO to any sensor or action interface.
use std::io::{self, Read};

const MAX_BYTES: u64 = 45_056;
const MAX_TOKENS: usize = 1_024;
const MAX_CANDIDATES: usize = 32;
const MAX_DESCRIPTOR: u32 = 1_000_000;

fn unsigned(field: &str) -> Option<u32> {
    if field.is_empty()
        || field.len() > 7
        || (field.len() > 1 && field.starts_with('0'))
        || !field.bytes().all(|byte| byte.is_ascii_digit())
    {
        return None;
    }
    field.parse::<u32>().ok().filter(|n| *n <= MAX_DESCRIPTOR)
}

fn signed(field: &str) -> Option<i64> {
    let digits = field.strip_prefix('-').unwrap_or(field);
    if digits.is_empty()
        || field.len() > 20
        || (digits.starts_with('0') && field != "0")
        || !digits.bytes().all(|byte| byte.is_ascii_digit())
    {
        return None;
    }
    field.parse().ok()
}

fn flag(field: &str) -> Option<bool> {
    match field {
        "0" => Some(false),
        "1" => Some(true),
        _ => None,
    }
}

fn take_n(values: &mut std::str::Split<'_, char>, len: usize) -> Option<Vec<i64>> {
    let mut result = Vec::with_capacity(len);
    for _ in 0..len {
        result.push(signed(values.next()?)?);
    }
    Some(result)
}

fn check(raw: &[u8]) -> Option<String> {
    if raw.len() as u64 > MAX_BYTES || !raw.is_ascii() {
        return None;
    }
    let mut record = std::str::from_utf8(raw).ok()?.strip_suffix('\n')?.split(' ');
    match record.next()? {
        "ORION_OBSERVATION_EQ_V1" => {
            let left = unsigned(record.next()?)? as usize;
            let right = unsigned(record.next()?)? as usize;
            if left > MAX_TOKENS || right > MAX_TOKENS {
                return None;
            }
            let a = take_n(&mut record, left)?;
            let b = take_n(&mut record, right)?;
            if record.next().is_some() {
                return None;
            }
            let value = if a == b { "EQUAL" } else { "DIFFERENT" };
            Some(format!("{value} 1 0"))
        }
        "ORION_REFERENCE_RANK_V1" => {
            let count = unsigned(record.next()?)? as usize;
            if count > MAX_CANDIDATES {
                return None;
            }
            let mut ranks = Vec::with_capacity(count);
            for index in 0..count {
                let separation = unsigned(record.next()?)?;
                let available = flag(record.next()?)?;
                let cost = unsigned(record.next()?)?;
                let latency = unsigned(record.next()?)?;
                let dependency = unsigned(record.next()?)?;
                let critical = flag(record.next()?)?;
                if available && separation > 0 {
                    let weighted = separation * if critical { 2 } else { 1 };
                    ranks.push((-(weighted as i32), dependency, latency, cost, index));
                }
            }
            if record.next().is_some() {
                return None;
            }
            ranks.sort_unstable();
            if ranks.is_empty() {
                return Some("ABSTAIN 1 0 no_eligible_reference -".into());
            }
            let places = ranks.iter().map(|row| row.4.to_string()).collect::<Vec<_>>().join(",");
            Some(format!("SELECTED 1 0 hypothetical_separation {places}"))
        }
        _ => None,
    }
}

fn main() {
    let mut raw = Vec::new();
    if io::stdin().take(MAX_BYTES + 1).read_to_end(&mut raw).is_ok() {
        if let Some(result) = check(&raw) {
            println!("{result}");
            return;
        }
    }
    println!("REFUSED 1 0 invalid_input -");
    std::process::exit(2);
}
