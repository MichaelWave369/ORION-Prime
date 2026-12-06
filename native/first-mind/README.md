# Native raw score parity experiment

This dependency-free Rust scorer reproduces the Python model's **raw numeric
scores**. It is not the public advisory interface. It does not validate
checkpoint integrity or provenance, apply the training-support/uncertainty
gate, interpret a grant, emit controls, access hardware, or run a simulator.
The Python advisory wrapper remains the reference. **Never treat a raw score
as an advisory, a safety decision, or an authorization.**

From the repository root (POSIX shell, Python 3.12+, Rust 1.85.1 verified):

```sh
rustc --edition 2021 -D warnings -O native/first-mind/main.rs -o /tmp/orion-mind-score
python native/first-mind/check.py --binary /tmp/orion-mind-score \
  --weights docs/evidence/first-mind/weights.json \
  --observation docs/evidence/first-mind/example-observation.json
```

On Windows, choose a writable location and give the executable an `.exe`
extension. The optional `--sha256` to the Python check binds the checkpoint
to an independently obtained byte digest; shape and report hashing alone do
not authenticate the artifact.

## Transport v1

The helper reads one ASCII, whitespace-delimited request on stdin. It binds
no paths or networking. A successful response is eleven whitespace-delimited
finite decimal values in Python target order. Malformed requests return exit
2 with no scores. To construct a request use `check.py`'s `request` helper
with a validated Python checkpoint. The fields, in order:

1. Header token `ORION_MIND_SCORE_V1`, head, horizon, number of features,
   number of targets (11), number of stumps (0–36).
2. Eleven positive target scales.
3. Per feature, an observation, training mean and standard deviation.
4. The ridge intercept then all feature coefficient rows (eleven numbers each).
5. The boosted intercept (eleven numbers).
6. Per stump, a zero-based feature index, a threshold, eleven left adjustments
   and eleven right adjustments.

The request is capped at 1,000,000 bytes, tokens at 64 bytes, features at 128,
and finite numeric magnitude at 10¹². The ensemble averages ridge and boosted
scores before converting back to physical units and applying the Python
clamps. The check uses all three heads and all four horizons, independently
constructed observations around actual coefficient-derived split thresholds,
and targeted malformed requests. It checks numeric agreement rather than
claiming byte identity: Rust's compensated dot products and Python's
`math.fsum` need not round identically.

This is neither an FFI/production integration nor independently validated
physical forecasting. No PhiBot, PhiOS or PhiKernel repository is changed.
