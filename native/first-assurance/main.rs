//! Standalone pure parity probe: one bounded witness record, no authority.
use std::io::{self, Read};
const MAX_TICK: u32 = 1_000_000;
const MAX_INPUT: u64 = 128;

fn uint(value: &str) -> Option<u32> {
    if value.is_empty() || value.len() > 7 ||
        (value.len() > 1 && value.starts_with('0')) ||
        !value.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    value.parse::<u32>().ok().filter(|&n| n <= MAX_TICK)
}

fn flag(value: &str) -> Option<bool> {
    match value {
        "0" => Some(false),
        "1" => Some(true),
        _ => None,
    }
}

fn evaluate(raw: &[u8]) -> Option<(&'static str, Vec<&'static str>)> {
    if raw.len() as u64 > MAX_INPUT || !raw.is_ascii() { return None; }
    let line = std::str::from_utf8(raw).ok()?.strip_suffix('\n')?;
    let mut fields = line.split(' ');
    if fields.next()? != "ORION_ASSURANCE_V1" { return None; }
    let t = uint(fields.next()?)?;
    let e = match fields.next()? {
        "-" => None,
        other => Some(uint(other)?),
    };
    let guardian = flag(fields.next()?)?;
    let state = flag(fields.next()?)?;
    let transition = flag(fields.next()?)?;
    let consistent = flag(fields.next()?)?;
    let sequencing = flag(fields.next()?)?;
    let budget = uint(fields.next()?)?;
    let critical = flag(fields.next()?)?;
    let abort = flag(fields.next()?)?;
    if fields.next().is_some() { return None; }
    let mut reasons = Vec::new();
    if abort { reasons.push("simulation_abort"); }
    if critical { reasons.push("critical_boundary"); }
    if !state { reasons.push("invalid_state"); }
    if !transition { reasons.push("invalid_transition"); }
    match e {
        None => reasons.push("missing_evidence"),
        Some(n) if n > t => reasons.push("future_evidence"),
        Some(n) if t - n > 2 => reasons.push("stale_evidence"),
        _ => (),
    }
    if !consistent { reasons.push("contradictory_evidence"); }
    if !guardian { reasons.push("guardian_unavailable"); }
    if !sequencing { reasons.push("unsafe_sequence"); }
    if budget == 0 { reasons.push("recovery_budget_exhausted"); }
    let decision = if abort {"ABORT"} else if critical {"STOP"} else
                   if reasons.is_empty() {"OBSERVE"} else {"HOLD"};
    Some((decision, reasons))
}

fn main() {
    let mut raw = Vec::new();
    if io::stdin().take(MAX_INPUT + 1).read_to_end(&mut raw).is_ok() {
        if let Some((decision, reasons)) = evaluate(&raw) {
            let details = if reasons.is_empty() { "-".into() } else { reasons.join(",") };
            println!("{} 1 0 {}", decision, details);
            return;
        }
    }
    println!("HOLD 1 0 invalid_input");
    std::process::exit(2);
}
