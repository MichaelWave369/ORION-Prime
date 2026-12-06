# First Clock Independence native probe

The probe duplicates the bounded Python oscillator interval inversion and
same-anchor overlap comparison. The input stamp, drift, offset, error bound,
and common anchor are supplied by the caller; this does not establish their
truth or authenticate a clock. Resource graph analysis is separate; Python
uses the previously parity-tested ORION witness graph kernel for ancestry.
No authority or clock synchronization is provided.

```sh
rustc --edition=2021 -D warnings -O native/first-clock-independence/main.rs -o /tmp/orion-clock-independence
python native/first-clock-independence/check.py --binary /tmp/orion-clock-independence
```

Transport: one ASCII LF-terminated record, single spaces, 160-byte cap:

- `ORION_CLOCK_INTERVAL_V1`, stamp, offset minimum/maximum, drift
  minimum/maximum, positive drift denominator, and residual uncertainty.
  Results report BOUNDED or REFUSED, simulation-only bit (1), authority bit
  (0), reason, and an inclusive interval `start:end` or `-`.
- `ORION_CLOCK_PAIR_V1`, left interval/unknown `-`, right interval/unknown
  `-`. Results report OVERLAP, DISJOINT, or UNKNOWN_ANCHOR, simulation and
  authority bits, and the interval intersection or `-`. Compare only in a
  common coordinate; an inclusive shared endpoint counts as overlap.
- Malformed records return `REFUSED 1 0 invalid_input -`, exit status 2.
  Well-formed but inconsistent calibration returns a semantic refusal,
  exit status 0. Units are integer seconds in the locked simulation model.
