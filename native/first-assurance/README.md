# Independent First Assurance monitor

The dependency-free Rust probe duplicates the narrow Python assurance monitor.
It reads one bounded ASCII witness record from standard input, checks
prerequisites and returns a simulation-only finding. It does not read a
checkpoint, authenticate witnesses, evaluate Council recommendations, actuate
hardware, or grant permissions. An `OBSERVE` finding is not permission or a
claim of safety.

From the repository root:

```sh
rustc --edition=2021 native/first-assurance/main.rs -O -o /tmp/orion-assurance-probe
python native/first-assurance/check.py --binary /tmp/orion-assurance-probe
```

The input is one newline-terminated record of at most 128 bytes. The header is
`ORION_ASSURANCE_V1`. Fields, in order, are tick, evidence tick (or `-`),
Guardian available, state valid, transition valid, evidence consistent,
sequencing valid, remaining budget, critical boundary, and simulated abort
request. Use one ASCII space between fields, canonical unsigned decimal
integers at most 1,000,000, and `0` or `1` for booleans.

The output is decision, simulation-only bit (`1`), execution-authority bit
(`0`), and comma-separated findings or `-`. Malformed transport yields
`HOLD 1 0 invalid_input` and exit code 2. Valid transport with future,
stale, or absent evidence produces an explicit evidence finding instead.
