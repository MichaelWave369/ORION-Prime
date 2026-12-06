//! Offline First Mind research scorer. No model admission or authority is represented.
use std::io::{self, Read, Write};

const INPUT_MAX: u64 = 1_000_000;
const FEATURE_MAX: usize = 128;
const TARGETS: usize = 11;
const STUMP_MAX: usize = 36;
const NUMBER_MAX: f64 = 1e12;
type Result<T> = std::result::Result<T, &'static str>;
type TargetVector = [f64; TARGETS];

struct Tokens<'a>(std::str::SplitAsciiWhitespace<'a>);

impl<'a> Tokens<'a> {
    fn take(&mut self) -> Result<&'a str> {
        let token = self.0.next().ok_or("truncated request")?;
        if token.len() > 64 {
            return Err("oversized token");
        }
        Ok(token)
    }

    fn size(&mut self, min: usize, max: usize) -> Result<usize> {
        let token = self.take()?;
        if !token.bytes().all(|b| b.is_ascii_digit()) {
            return Err("invalid count");
        }
        let n = token.parse::<usize>().map_err(|_| "invalid count")?;
        if !(min..=max).contains(&n) {
            return Err("invalid count");
        }
        Ok(n)
    }

    fn number(&mut self) -> Result<f64> {
        let n = self.take()?.parse::<f64>().map_err(|_| "invalid number")?;
        if !n.is_finite() || n.abs() > NUMBER_MAX {
            return Err("out-of-bounds number");
        }
        Ok(n)
    }

    fn targets(&mut self) -> Result<TargetVector> {
        let mut result = [0.; TARGETS];
        for v in &mut result {
            *v = self.number()?;
        }
        Ok(result)
    }
}

/// Neumaier's compensated summation for a fixed-order dot product. This is
/// not bit-identical to Python math.fsum; the parity check uses a tolerance.
fn accumulate(sum: &mut f64, correction: &mut f64, term: f64) {
    let next = *sum + term;
    if sum.abs() >= term.abs() {
        *correction += (*sum - next) + term;
    } else {
        *correction += (term - next) + *sum;
    }
    *sum = next;
}

fn score(raw: &str) -> Result<TargetVector> {
    if raw.len() as u64 > INPUT_MAX || !raw.is_ascii() {
        return Err("invalid request encoding or length");
    }
    let mut token = Tokens(raw.split_ascii_whitespace());
    if token.take()? != "ORION_MIND_SCORE_V1" {
        return Err("unrecognized protocol");
    }
    let mode = token.take()?;
    if !matches!(mode, "ridge" | "boosted" | "ensemble") {
        return Err("unrecognized score head");
    }
    let horizon = token.size(6, 168)?;
    if !matches!(horizon, 6 | 24 | 72 | 168) {
        return Err("unrecognized horizon");
    }
    let d = token.size(1, FEATURE_MAX)?;
    if token.size(TARGETS, TARGETS)? != TARGETS {
        return Err("unrecognized target layout");
    }
    let steps = token.size(0, STUMP_MAX)?;
    let scales = token.targets()?;
    if scales.iter().any(|scale| *scale <= 0.) {
        return Err("invalid scale");
    }
    let mut z = Vec::with_capacity(d);
    for _ in 0..d {
        let input = token.number()?;
        let mean = token.number()?;
        let std = token.number()?;
        if std < 1e-6 {
            return Err("invalid normalization");
        }
        z.push((input - mean) / std);
    }
    let mut ridge = token.targets()?;
    let mut correction = [0.; TARGETS];
    for value in &z {
        let coeff = token.targets()?;
        for j in 0..TARGETS {
            accumulate(&mut ridge[j], &mut correction[j], value * coeff[j]);
        }
    }
    let mut boosted = token.targets()?;
    for _ in 0..steps {
        let feature = token.size(0, d - 1)?;
        let threshold = token.number()?;
        let left = token.targets()?;
        let right = token.targets()?;
        let branch = if z[feature] <= threshold { left } else { right };
        for j in 0..TARGETS {
            boosted[j] += branch[j];
        }
    }
    if token.0.next().is_some() {
        return Err("unexpected trailing input");
    }
    let mut output = [0.; TARGETS];
    for i in 0..TARGETS {
        let r = ridge[i] + correction[i];
        let value = match mode {
            "ridge" => r,
            "boosted" => boosted[i],
            "ensemble" => (r + boosted[i]) * 0.5,
            _ => unreachable!(),
        } * scales[i];
        if !value.is_finite() {
            return Err("overflow");
        }
        output[i] = match i {
            0 => value.clamp(1., (horizon + 1) as f64),
            2 | 10 => value.clamp(0., 1.),
            _ => value.max(0.),
        };
    }
    Ok(output)
}

fn run() -> Result<()> {
    let mut raw = String::new();
    io::stdin().lock().take(INPUT_MAX + 1).read_to_string(&mut raw).map_err(|_| "input read failed")?;
    let row = score(&raw)?;
    let mut stdout = io::stdout().lock();
    for (i, x) in row.iter().enumerate() {
        if i > 0 {
            write!(stdout, " ").map_err(|_| "output write failed")?;
        }
        write!(stdout, "{x:.17e}").map_err(|_| "output write failed")?;
    }
    writeln!(stdout).map_err(|_| "output write failed")
}

fn main() -> std::process::ExitCode {
    match run() {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(reason) => {
            eprintln!("First Mind score refused: {reason}");
            std::process::ExitCode::from(2)
        }
    }
}
