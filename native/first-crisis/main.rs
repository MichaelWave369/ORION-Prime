//! Independent native copy of the synthetic, advisory-only watchdog decision.
use std::io::{self, Read};
const MAX_CLOCK: u32 = 1_000_000;
const MAX_BYTES: usize = 256;

// An intentionally small, strict ASCII transport: header + ten tokens.
fn number(s: &str) -> Result<u32, ()> {
    if s.is_empty() || !s.bytes().all(|b| b.is_ascii_digit()) || s.len() > 7
        || (s.len() > 1 && s.starts_with('0')) {
        return Err(());
    }
    let v = s.parse::<u32>().map_err(|_| ())?;
    if v > MAX_CLOCK { Err(()) } else { Ok(v) }
}
fn optional(s: &str) -> Result<Option<u32>, ()> {
    if s == "-" { Ok(None) } else { number(s).map(Some) }
}
fn boolean(s: &str) -> Result<bool, ()> {
    match s { "0" => Ok(false), "1" => Ok(true), _ => Err(()) }
}
fn evaluate(raw: &[u8]) -> Result<(&'static str, bool, Vec<&'static str>), ()> {
    if raw.len() > MAX_BYTES || !raw.is_ascii() { return Err(()); }
    let input = std::str::from_utf8(raw).map_err(|_| ())?;
    let fields = input.split_ascii_whitespace().collect::<Vec<_>>();
    let [header, tick, hb, progress, snapshot, unavailable, valid, expires, guardian, budget, retries] =
        fields.as_slice() else { return Err(()); };
    if *header != "ORION_WATCHDOG_V1" { return Err(()); }
    let clock = number(tick)?;
    let marks = [optional(hb)?, optional(progress)?, optional(snapshot)?];
    if marks.iter().flatten().any(|&m| m > clock) { return Err(()); }
    let mask = number(unavailable)?;
    if mask > 511 { return Err(()); }
    let valid = boolean(valid)?;
    let guardian_lost = !boolean(guardian)? || mask & (1 << 7) != 0;
    let expire = optional(expires)?;
    let no_budget = number(budget)? == 0;
    let no_retry = number(retries)? >= 2;
    let expired = expire.is_some_and(|e| e < clock);
    let old = |i: usize, age| marks[i].map_or(true, |t| clock - t > age);
    let missing = old(0, 2);
    let stalled = old(1, 3);
    let stale = old(2, 1);
    let mut findings = Vec::new();
    for (condition, label) in [
        (missing, "missing_heartbeat"), (stalled, "stalled_processing"),
        (stale, "stale_snapshot"), (mask != 0, "unavailable_specialist"),
        (!valid, "invalid_output"), (expired, "expired_proposal"),
        (guardian_lost, "guardian_unavailable"), (no_budget, "budget_exhausted"),
        ((missing || stalled) && no_retry, "retry_limit"),
    ] { if condition { findings.push(label); } }
    if guardian_lost || no_budget { return Ok(("hold", false, findings)); }
    if findings.is_empty() { return Ok(("monitor", false, findings)); }
    let restart = (missing || stalled) && !no_retry && !stale && valid && !expired;
    Ok(("deterministic_fallback", restart, findings))
}
fn main() {
    let mut data = Vec::new();
    if io::stdin().take((MAX_BYTES + 1) as u64).read_to_end(&mut data).is_err() {
        std::process::exit(2);
    }
    match evaluate(&data) {
        Ok((mode, restart, findings)) => {
            println!("{} {} none {}", mode, u8::from(restart),
                if findings.is_empty() { "-".to_owned() } else { findings.join(",") });
        },
        Err(()) => {
            println!("hold 0 none invalid_input");
            std::process::exit(2);
        },
    }
}
