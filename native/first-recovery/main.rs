//! Standalone, bounded recovery witness count and transition parity probe.
use std::io::{self, Read};

const MAX_INPUT: u64 = 320;
const MAX_WITNESSES: usize = 12;
const MAX_STREAK: u64 = 1_000_000;

fn uint(value: &str) -> Option<u64> {
    if value.is_empty() || value.len() > 20
        || (value.len() > 1 && value.starts_with('0'))
        || !value.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }
    value.parse::<u64>().ok()
}

fn independent(masks: &[u64], used: u64) -> usize {
    let Some((&head, remaining)) = masks.split_first() else {
        return 0;
    };
    if head & used != 0 {
        return independent(remaining, used);
    }
    let with_head = 1 + independent(remaining, used | head);
    if with_head == masks.len() {
        return with_head;
    }
    with_head.max(independent(remaining, used))
}

fn evaluate(raw: &[u8]) -> Option<(&'static str, usize, &'static str)> {
    if raw.len() as u64 > MAX_INPUT || !raw.is_ascii() {
        return None;
    }
    let line = std::str::from_utf8(raw).ok()?.strip_suffix('\n')?;
    let mut fields = line.split(' ');
    if fields.next()? != "ORION_RECOVERY_GATE_V1" {
        return None;
    }
    let streak = uint(fields.next()?)?;
    let required = uint(fields.next()?)?;
    let qualified = match fields.next()? {
        "0" => false,
        "1" => true,
        _ => return None,
    };
    let minimum = uint(fields.next()?)?;
    let size = uint(fields.next()?)?;
    if streak > MAX_STREAK || !(1..=MAX_STREAK).contains(&required)
        || !(1..=MAX_WITNESSES as u64).contains(&minimum)
        || size > MAX_WITNESSES as u64
    {
        return None;
    }
    let mut masks = [0u64; MAX_WITNESSES];
    for mask in &mut masks[..size as usize] {
        *mask = uint(fields.next()?).filter(|&value| value != 0)?;
    }
    if fields.next().is_some() {
        return None;
    }
    let count = independent(&masks[..size as usize], 0);
    Some(if !qualified {
        ("REFUSED", count, "evidence_unqualified")
    } else if count < minimum as usize {
        ("WAIT", count, "insufficient_independent_witnesses")
    } else if streak < required {
        ("WAIT", count, "streak_incomplete")
    } else {
        ("VERIFIED", count, "recovery_witnessed")
    })
}

fn main() {
    let mut raw = Vec::new();
    if io::stdin().take(MAX_INPUT + 1).read_to_end(&mut raw).is_ok() {
        if let Some((state, count, reason)) = evaluate(&raw) {
            println!("{state} {count} 1 0 {reason}");
            return;
        }
    }
    println!("REFUSED 0 1 0 invalid_input");
    std::process::exit(2);
}
