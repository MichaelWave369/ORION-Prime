# First Mind validation | OP-004-E01

**Delivered: reproducible forecasting research implementation. Model: NOT_PROMOTED.**
No change to First Garden behavior or execution authority.

## Inherited baseline and local checks

- Base main: `ddf8f4fdc9dc8abcb882e975ce802cabcc4d30eb`. All 90 original
  tests passed before implementation. First Garden's full 39-experiment
  campaign (38,259 hours) reproduced byte-for-byte:
  `5404ec2a801dbb58b05d0adc5339e967ae80ac47ea2966bfcea12c7a70b72279`.
  No revision to inherited evidence or historical failures.
- New local suite: **104 total tests**, including malformed, missing,
  unsupported, mis-pinned, re-sealed, incompatible-weight and leakage
  checks; causal time alignment and simulation-only counterfactuals.
- A separate Linux/Python 3.12.16 CLI run regenerated all five evidence
  files byte for byte, including full refit and re-evaluation. Byte identity
  beyond the verified environments is not promised.
- Linux Rust 1.85.1, exact retained weights: **243 parity vectors**, across
  four horizons, three trained heads, actual threshold neighborhoods and the
  retained example. Maximum observed absolute/normalized error 0; tolerance
  1e-10 normalized. **15** malformed packets rejected with no scores.
  This verifies raw scoring only, not control, advisory policy or Rust plant parity.
- Offline Chromium 131 desktop and 360 px mobile: actual final report
  inspection, horizon switch, malicious markup inert, wrong-schema/oversize
  rejection, no requests/page errors, and no horizontal document overflow.
- Approximately 58.5 μs median and 81.0 μs p95 CPU raw ridge scoring over
  1,000 warm calls in one Dot Cloud run; excludes ingestion, calibration,
  admission, simulator and I/O. This is a host observation, not replay evidence.

### WaveLab read-only inventory

Windows build 26200 x64; Intel Core Ultra 9 285K, 24 logical processors;
RTX 5070, driver 610.88, 12,227 MiB reported by `nvidia-smi`.
`rustc`/`cargo` 1.100.0 stable x86_64-pc-windows-msvc, rustup 1.29.3;
Visual Studio C++ component 18.9.12112.369 located, not exercised.
Python 3.14.0 imports torch 2.10.0+cu128 (CUDA build 12.8) with missing-NumPy
warning; SciPy/sklearn imports failed, and XGBoost, ONNX Runtime, TensorFlow
and CuPy were absent from that interpreter. No GPU kernels, training,
installations, hardware linking or configuration changes on WaveLab.
For the small benchmark, CPU standard library is the reproducible default.

## Benchmark result

Unitless normalized MAE compares all eleven targets and horizons on matched
usable windows (lower is better). There are 588 held-out windows including
36 deliberately missing; raw scores use 552. Test forecasts include raw
diagnostic predictions that the advisory gate would refuse.

| Candidate | Validation selection nMAE | Held-out nMAE |
|---|---:|---:|
| Persistence | 0.170808 | 0.258069 |
| Nominal physics | 0.025094 | **0.075415** |
| Ridge | **0.100786** (learned) | 0.189210 |
| Boosted | 0.350434 | 0.453003 |
| Ensemble | 0.205925 | 0.293668 |

Ridge reduced test error **26.7% versus persistence**, but had **2.51×**
nominal physics's error. Test misses/false alarms across windows: ridge
**6 / 72**, nominal physics **1 / 0**, persistence **91 / 0**. Ridge's
6 h interval coverage was **79.3%**, below the 80% floor, and its advisory
support gate would allow **416/588** windows (70.7%), below the 75% floor
even before the non-promotion rejection. Four horizons are reported
individually; raw warnings include windows during an ongoing shortfall,
so conditional lead is not an independent onset-forecast result.
The report separately retains distinct event-tick leads before the next hour,
the confusion matrices, selective losses, worst missions and error examples.
Power collapse produced ridge's worst held-out mission. Glitches in
availability or a failure to certify the model were not silently treated
as correct forecasts.

Selection was among learned candidates on dedicated validation missions.
Both validation and test must beat both baselines by 1%, plus test miss,
coverage and support thresholds. None of the five promotion checks passed.
Physics's full current synthetic state grants it an observable advantage;
the result is not a theorem that learning cannot improve an equal-input
baseline. See the [dataset card](FIRST-MIND-DATASET-CARD.md) and
[model card](FIRST-MIND-MODEL-CARD.md).

## Evidence pins

| Artifact | SHA-256 of exact file bytes |
|---|---|
| `model-manifest.json` | `4c8d0caca15af5be78e78a24ebc00ae68e19565a09b04a0b56954c7c0b98a8ad` |
| `dataset-manifest.json` | `7e3dae7a646194f7dcad74c3ed8940c0be83b4512eeade34d5037b52f8df8ee8` |
| `weights.json` | `c95f848df911a917f1443d1c7e6c65d511af80c008a8696656191b1f7bfb8ee7` |
| `evaluation.json` | `09d3db8a24b6567362be526e0e39d4834e83f17a769a74e962f46d06e4d95107` |
| `example-observation.json` | `bf320f46a6d0c493c6d13a21b58889650011d92c0326b8e19ea5d8cedbf0c3ff` |
| optional regenerated `dataset-rows.json` | `fc4aec49915d719cf5bedc03e3c512ef3e11c4ba43b6fe4f213e9592ababf013` |

[Retained evidence directory](evidence/first-mind). Exact hashes are not
signatures. Reproduce using the [offline CLI](FIRST-MIND.md), not by trusting
a screenshot or the Observatory's display.

**Recommended next experiment, not authorized by this record:** develop an
equal-telemetry nominal comparator and a small physics-residual model, then
rerun on a genuinely new holdout with missing-data and drift-specific
metrics. First Council could then carry separate forecast, provenance,
abstention and authorization evidence, without delegating control. No
external integration, hardware qualification or production decision follows.

### Windows checkout correction

The first hosted Windows 3.12 job refused the dataset manifest with a byte
hash mismatch after checkout. Git's Windows line-ending conversion can
change these pinned files even though JSON semantics remain unchanged.
The exact-file verifier is intentionally unchanged. The PR now disables
end-of-line conversion for this evidence directory; the original evidence
and manifest pins remain byte-identical.
