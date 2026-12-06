# First Temporal Corroboration native probe

The probe compares bounded receiver-local clock evidence, not wall time. It
cannot synchronize clocks, measure clock independence, authenticate an
echo, or grant permission. Both Python and Rust require the entire calibrated
capture interval to satisfy freshness and temporal ordering before counting
it as fresh. Provenance and dependency masks are caller-supplied evidence.

```sh
rustc --edition=2021 -D warnings -O native/first-temporal-corroboration/main.rs -o /tmp/orion-temporal-probe
python native/first-temporal-corroboration/check.py --binary /tmp/orion-temporal-probe
```

The parity probe reads one newline-terminated ASCII record, at most 384 bytes,
single-space delimited. In order: `ORION_TEMPORAL_CLOCK_V1`, receiver current
time, receiver arrival time, source timestamp, minimum conversion offset,
maximum conversion offset, residual uncertainty, maximum age, packet sequence,
source domain, receiver domain, trusted provenance flag, previous sequence,
previous arrival time, source and receiver dependency masks, expected
challenge, echoed challenge, challenge issue time. Missing optional fields
(previous sequence/arrival and challenge fields) are `-`. Times, uncertainties,
domain IDs and challenge IDs are unsigned 0 to 1,000,000; offsets can be
negative, magnitude at most 1,000,000. Masks are unsigned 64-bit integers
(zero denotes unknown). The output is status, simulation-only bit, execution
authority bit, interval endpoints separated by `:`, disclosed independence
flag, challenge-verified flag, comma-separated reasons (or `-`). Malformed
transport returns `REFUSED 1 0 - 0 0 invalid_input` with exit status 2.
