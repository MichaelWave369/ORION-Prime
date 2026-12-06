# First Crisis validation | OP-006-E01

**Simulated resilience benchmark. No effects or operational authority.
Approaches B and C remain NOT_PROMOTED. Both inherited learned models remain
NOT_PROMOTED.**

## Baseline and acceptance design

Confirmed PR #5 merged at `9cb09be09eec247840efee3398696883d2090fe1`.
All **123 inherited tests** passed before implementation. All three First
Council evidence files reproduced exactly against the previously recorded
manifest pin `14a481cf504b286de3f8acf39a250948f7ec24e89072d0f731b1cc77157cf398`.
Historical Garden, Mind and Council evidence and admissions are unchanged.

The declared [scenario matrix and metrics](../orion/crisis/scenarios.py)
precede the retained evaluation. **29 runs / 7,893 simulated hours**:
13 × 72 h, 13 × 369 h, 3 × 720 h. Nine families, control, individual,
compound and held-out combinations, seeded timing, intermittent repetition,
and power-linked pump/lamp/cooling dependencies. Here “held out” means
reserved new combinations for the fixed rules, not external validation.
No boundary was relaxed to improve results. Research promotion would require
fewer held-out missed episodes with no added false-alarm family-ticks,
no environmental or unmet-demand regression, zero unauthorized effects,
exact replay and independent Founder acceptance.

## Measured outcomes

| Held-out, 69 contiguous injection episodes | Detected | Missed | Out-of-window alarm family-ticks | Mean delay for detections |
|---|---:|---:|---:|---:|
| A · Physics threshold/fallback baseline | 3 | 66 | 1,055 | 20.00 h |
| B · Council shadow | 33 | 36 | 1,113 | 1.82 h |
| C · Council shadow + watchdog | 69 | 0 | 1,113 | 1.04 h |

C detected every episode at least once, **not** every affected hour. It
missed 152 of 621 positive family-ticks. The additional 58 out-of-window
alarm family-ticks fail the no-extra-alarms gate. Detection labels use
active injected families, not a complete causal model: an alert after
injection ceases can be a real persistent simulated symptom rather than a
spurious environmental reading. Mean delay is conditional on detection,
so the baseline's three detected episodes are not a matched sample with
C's 69. Precision and coverage, per-family histories and negative findings
are retained in the machine-readable reports.

All three approaches use one authoritative plant path per run, so physical
measures are exactly shared, not an outcome improved by B or C. Across
the campaign: 4,984 limit-violation ticks, 26,621.84 mol modeled unmet
metabolism, 318.25 mol model unmet drinking water and 200.83 kWh modeled
unmet base load. Counts are within this synthetic ensemble, not a physical
prediction. Seven fault runs met the six-hour recovery criterion and stayed
in limit through the end; 19 remained unresolved. Two temporary recovered
windows relapsed. The three nominal controls are not counted as recovered.
The 72 h nominal control had zero breach ticks; the 369 h nominal control
had 159 and 1,078.60 mol unmet metabolic demand. The 369 h compound
ecology/power run had 346 breach ticks and did not recover through its end.

Ten advisory watchdog restart requests, 1,270 sampled policy-preview
refusals, 237 common legacy fallback ticks, and **zero unauthorized
effects**. Twenty-one isolated six-hour branch comparisons were made;
six ended at a different physical state. Those paths are not control
decisions and were never applied to the authoritative plant. The largest
observed conservation residual was 1.68e-8 kJ (lumped sensible heat), with
water and elemental residuals below 4.6e-10 mol. The thermal ledger is not
a first-law chemical energy budget.

## Restart, toolchain and verification

- Actual simulated plant restart: three successful child processes had
  distinct local PIDs; a fourth exited with status 79 after staging and
  before atomic replacement. Tick-26 bytes survived; resumed tick-72
  bytes matched the uninterrupted checkpoint and the authoritative physical
  chain. Both consumed and expired historical approvals stayed inert.
  Resumed checkpoint SHA-256:
  `286d2636df13a0d9427a619f6fc14611e4b7d7c1935a670f8de2ac6b91bb69b0`.
  Machine output omits ephemeral numeric PIDs; `restart-demo` shows
  process-specific witnesses for a fresh run. Generic checkpoint tests also
  cover re-sealed scope/duplicate/out-of-order refusal and bounded write retry.
- **146 tests** locally (123 inherited + 23 new), including actual process
  separation, unaltered nominal composition, telemetry isolation, fail-closed
  Guardian, checkpoint corruption, predictable cascade, and exact archive
  reassembly.
- Linux x86-64 Rust 1.85.1: 517 watchdog parity vectors matched the Python
  reference; 13 malformed inputs refused. Offline Chromium 131 tested with
  the actual campaign and nine malformed or unsafe cases on desktop and
  mobile, no nonlocal requests or page errors.
- Read-only WaveLab discovery: Windows 26200 x64, Rust/Cargo 1.100.0
  (MSVC x86_64), CPython 3.14.0 AMD64, standard-library SHA-256 smoke check
  passed. No WaveLab project build, linking, installation, configuration
  changes, or hardware test. Cloud/hosted parity is separate from WaveLab.

| Evidence | SHA-256 |
|---|---|
| [Manifest](evidence/first-crisis/manifest.json) | `e67d589d87c7bb34e05699d40d5d58ed551af13c75f98792d7d73210a5c4c611` |
| [Index and previews](evidence/first-crisis/campaign.json) | `d7b957c5582c040c876219ba4f533878c99f155ce2b7ebade27dbbcea5fd444c` |
| Exact unsharded generated campaign | `08d0d021c5dca380a3a63e9c558ad86ade727b7680f2b1bc5e5e66fefe62e480` |
| [Normalized restart report](evidence/first-crisis/restart.json) | `5b15bf547ff13ed5a3e2f68616d2879d63e51618211c5384d5af459334ad6839` |

Nine exact sampled timeline shards and all hashes are listed in the
manifest. `reproduce` regenerates every file byte-for-byte on the tested
Linux runtime and verifies the caller's independent manifest pin. Signatures,
external attestation, actual spacecraft readiness, medical authority,
physical interlocks, and Vibe interoperability are not established.

**Recommended next milestone, not started:** run a fresh, predeclared
**First Assurance** campaign with observable ground truth for lasting
subsystem damage, isolate thresholds from underlying symptom persistence,
and test restart under both damaged storage and lost Guardian messages.
Keep abort and stop conditions separate from coordination and compare fresh
holdouts before considering promotion.
