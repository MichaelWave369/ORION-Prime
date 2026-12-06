# Operation First Mind | OP-004 v0.1

First Mind is ORION-Prime's first fitted forecasting specialist. It learns from
the First Garden **simulator only**, not from organisms, hardware, crew, or
physical habitat measurements. Neither training, inference, nor playback
creates permission. **Ridge was selected for analysis, not promoted.** The
nominal physics baseline remained better on the held-out campaign.

## Try it offline

Python 3.12+ standard library only. Clone or extract a reviewed revision.
Then run these commands from its root (POSIX shell):

```sh
B=docs/evidence/first-mind
PIN=4c8d0caca15af5be78e78a24ebc00ae68e19565a09b04a0b56954c7c0b98a8ad
python -m orion.mind reproduce --bundle "$B" --manifest-sha256 "$PIN"
python -m orion.mind infer --bundle "$B" --manifest-sha256 "$PIN" --observation "$B/example-observation.json"
python -m orion.mind infer --bundle "$B" --manifest-sha256 "$PIN" --observation "$B/example-observation.json" --research-probe
python -m orion.mind benchmark-latency --bundle "$B" --manifest-sha256 "$PIN" --observation "$B/example-observation.json"
python -m orion.mind counterfactual --mission train-36900 --tick 120 --hours 24
python -m orion.mind train --output-dir first-mind-regenerated --include-rows
```

On PowerShell use `$B = 'docs/evidence/first-mind'` and `$PIN = '…'`, then
the same Python invocations. The output directory must not already exist. If a
run aborts, keep its partial output separate; use a fresh directory for replay.
The default output abstains with `model_not_promoted`. The explicit research
probe bypasses **only** that disposition, not telemetry support or uncertainty
checks, and returns no controls. Open [the offline Observatory](first-mind-observatory.html)
and choose [evaluation.json](evidence/first-mind/evaluation.json) to inspect the
benchmark. The viewer is a presentation layer, not an integrity check.

## Observation, inference, and authority

```text
Pinned Garden plant → clocked synthetic telemetry → lagged observation
  train missions → fitted ridge/stumps → data-only checkpoint
  separate validation missions → selection / empirical error intervals
  held-out fault families → measured score, misses, abstentions and eligibility
  caller-pinned checkpoint + synthetic observation → forecast or abstention (authority: none)
```

The learned path never calls Garden's intent factory, admission gate, hardware,
model service or execution layer. The earlier Garden adviser and gate are
unchanged. The **separate** counterfactual command runs an inspectable nominal
simulation with standard vs half lamp demand, from an identical synthetic state.
It does not use trained weights, foresee hidden faults, run arbitrary policies,
or authorize a change. In the retained 24 h example, halving lamp demand raises
minimum battery by 16.18 kWh and lowers terminal habitat O₂ by 0.059 kPa under
this model only. This is a modeled trade-off, not a recommendation.

The input envelope `orion.ecologist.observation.v1` specifies domain
`synthetic_first_garden`, `horizon_h` in {6,24,72,168}, and one ordered
47-number `features` array or null for missing telemetry. Units, preprocessing
and order live in the [dataset card](FIRST-MIND-DATASET-CARD.md). Numeric input
must be finite, dimensioned, and within the supported domain; explicit missing
values abstain. Extra fields and malformed schemas are rejected.

The output envelope `orion.ecologist.advisory.v1` binds the model identity and
version, pinned manifest, weight and dataset fingerprints, canonical input and
artifact hashes, point estimates, empirical intervals and decision status.
It emits no path, command, grant or effect. Manifest and checkpoint hashes verify
bytes only against a known-good pin, not provenance, authorship or approval.
A pin obtained from the same untrusted directory provides no independent trust.

## PhiBot Foundry and Rust

Read-only comparison against [PhiBot Foundry at cd5c5f5](https://github.com/MichaelWave369/phibot/tree/cd5c5f5c406e5788b8ad9fa34ab20aeaab4353bd/model-foundry):
borrow proposal-vs-authority separation, schema/version identity, checkpoint
hash, bounded inference inputs, artifact hash and evaluator receipts. Foundry's
allowlist and native checkpoint ABI are specific to its registered specialists;
Ecologist is **not** a native Foundry artifact. The two systems also differ on
whether the canonical object hash includes a final LF. A future adapter would
need explicit identity registration plus canonicalization, validation and
round-trip tests; no external repositories changed.

The [native parity experiment](../native/first-mind/README.md) is a dependency-free
Rust raw scorer. It has no direct authority, no FFI deployment, and no
PhiOS/PhiKernel integration. The Rust adapter uses the validated coefficients
from Python and numeric transport across an explicit boundary. The Python
record remains the reference for simulator, gate, uncertainty and provenance.
