# First Recovery native witness gate

The dependency-free Rust probe reproduces the pure witness gate used by the
Python verifier. It counts the maximum pairwise-disjoint subset of at most 12
witness domain masks and checks the minimum witness and streak thresholds.
It does not validate provenance, freshness, horizon semantics, a completed
challenge, or how the Python verifier groups transitive dependencies. It
cannot authorize an action, signal equipment, or advance any persistent
state. A `VERIFIED` return concerns only the submitted simulation predicate.

From the repository root:

```sh
rustc --edition=2021 -D warnings -O native/first-recovery/main.rs -o /tmp/orion-recovery-probe
python native/first-recovery/check.py --binary /tmp/orion-recovery-probe
```

The one-record interface is ASCII, newline terminated, with exactly one space
between fields, at most 320 bytes. In order: `ORION_RECOVERY_GATE_V1`,
current streak, required streak, qualified (`0` or `1`), minimum independent
witnesses, number of masks, then the masks in canonical unsigned decimal.
Streaks are at most 1,000,000, required streak is nonzero, minimum is 1 to 12,
and masks are nonzero unsigned 64-bit values. Output: state, independent
count, simulation-only bit (`1`), authority bit (`0`), reason. Malformed
records produce `REFUSED 0 1 0 invalid_input`, exit code 2.
