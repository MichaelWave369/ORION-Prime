# First Discriminating Observation native probe

The probe accepts one bounded record and returns only a simulation result. No
sensor data is read, no action or resource access is granted, and no actual
measurement enters candidate ranking. Exact equality concerns the submitted
integer projection only, not complete equivalence of real environments.

From the repository root:

```sh
rustc --edition=2021 -D warnings -O native/first-discriminating-observation/main.rs -o /tmp/orion-discrimination-probe
python native/first-discriminating-observation/check.py --binary /tmp/orion-discrimination-probe
```

Each record is ASCII, newline terminated, at most 45,056 bytes, separated by
exactly one space, with canonical decimal integers.

- `ORION_OBSERVATION_EQ_V1`, left and right token counts (at most 1,024
  each), then the left and right vectors (signed 64-bit). Outputs
  `EQUAL 1 0` or `DIFFERENT 1 0`. Empty vectors compare equal, but do not
  establish that a relevant observation exists.
- `ORION_REFERENCE_RANK_V1`, descriptor count (at most 32), then each row:
  hypothetical separation, availability flag, cost, latency, known
  dependency risk, critical flag. Numeric descriptors are 0 to 1,000,000;
  flags are 0 or 1. Output is status, simulation-only bit, authority bit,
  reason, and comma-separated input indexes in priority order or `-`.
  Unavailable/zero-separation entries are excluded. Criticality doubles
  hypothetical separation; ties sort by increasing dependency, latency,
  cost, then input index. Ordering is advisory.
- Malformed transport returns `REFUSED 1 0 invalid_input -` with exit 2.
