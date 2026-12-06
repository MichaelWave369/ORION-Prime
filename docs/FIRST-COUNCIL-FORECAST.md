# First Council | locked forecasting follow-up

**Simulation only. NOT_PROMOTED. No authority.** This standalone CPU
experiment is neither part of the Council's advisory path nor a physical
forecast. It neither changes First Mind artifacts nor calls its advisory
admission as if the diagnostic ridge score were authorized.

Reproduce the report from the repository root:

```sh
python -c "from orion.council.forecast import build; from orion.mind.model import encode; import sys; sys.stdout.buffer.write(encode(build()))" > council-forecast-reproduced.json
```

This uses the Python standard library. Compare the exact bytes against the
[retained report](evidence/first-council/forecast.json), SHA-256
`167098c0a70541e1275b4eadccabc92e6f876fb158c97f24c4eb9cfd417f8b56`.
The old ridge checkpoint is byte-pinned to
`c95f848df911a917f1443d1c7e6c65d511af80c008a8696656191b1f7bfb8ee7`
and neither refitted nor selected using prior test results.

## Design

- 27 newly seeded missions (12,501 simulated trajectory hours) with nine
  disjoint named compound families, five anchors per mission and four shared
  horizons (6/24/72/168 h). Whole-mission partitions are 9 train, 6
  calibration, and 12 test. The manifest binds generator inputs, exact row
  hashes, the training-fit fingerprint and empirical radii. All mission IDs,
  family names, and seeds are disjoint from First Mind. Compound mechanisms
  still reuse the same synthetic simulator, so this is not an independent
  physical validation.
- All available methods receive the **same rounded 47-feature vector** and
  horizon. Physics reconstructs a partial synthetic twin from observed
  battery, reservoir, gas partials/pressure, temperatures, biomass, nutrition
  buffer, light phase and mode, then projects nominal Garden dynamics. It
  fills unmeasured reservoirs with fixed defaults, treats unobserved
  atmosphere remainder as inert, and uses a fixed 80/20 food-reserve split.
  These are projection assumptions, not observed state. There is no hidden
  true plant state or future fault schedule passed to any predictor.
- Physics-residual ridge fits normalized errors only on new train missions.
  The hybrid mixes it equally with nominal physics only within expanded
  training feature ranges and normalized disagreement ≤ 0.2, otherwise
  retaining nominal physics. Its empirical interval is the 90th percentile
  of per-mission maximum errors on the six distinct calibration missions,
  not a guaranteed probability or physical safety bound.
- Stresses include low reservoirs/reseed, extended dark/cooling, pump/solar
  losses with observation-only service CO₂ drift, and nutrient/cooling
  failures with missing input. Drift controls compare the identical mission,
  clock, and labels without measurement bias. Missing lag windows remain
  missing rather than being filled from labels or future measurements.
- Predeclared diagnostics require at least 5% lower test nMAE than each of
  persistence, nominal physics and locked ridge plus ≥90% hybrid empirical
  interval coverage. Even a passing candidate would require separate human
  acceptance. Auto-promotion and execution are unavailable.

## Results

Normalized mean absolute error (lower is better), 204 shared scored test
windows out of 240. Each horizon has 51 scored windows of 60.

| Method | Overall nMAE | Drift (36) | Matched clean control (36) | Event misses / false positives |
|---|---:|---:|---:|---:|
| Persistence | 0.202184 | 0.203918 | 0.203918 | 48 / 0 |
| Equal-telemetry nominal physics | **0.069071** | **0.084413** | **0.087602** | 2 / 0 |
| Locked First Mind ridge | 0.219129 | 0.321890 | 0.309630 | 2 / 21 |
| Physics-residual ridge | 0.110492 | 0.120608 | 0.124326 | 0 / 2 |
| Uncertainty-aware hybrid | 0.071946 | 0.092852 | 0.095885 | 1 / 1 |

The 36 missing windows had no prediction from any method. Event counts are
window-level (forecast first metabolic shortfall within horizon); windows
within one mission are correlated and can contain the same event.
Hybrid interval coverage was 95.0% over scalar target-window comparisons,
with 104/204 windows falling back to nominal physics. Hybrid error was
4.2% **higher** than nominal physics, so it failed promotion. Its one fewer
miss also came with one additional false alarm; the comparison is not
uniformly favorable. Observation drift raised error for locked ridge in the
matched subset but reduced some aggregate physics/residual errors; this does
not prove resilience to sensor drift beyond these 36 windows.

This small deterministic benchmark cannot establish independent sensor
reliability, guarantee any uncertainty coverage, or replace the independent
authorization boundary. Training weights for the new residual are
reproducible via the fit and fingerprint, not deployed artifacts.
