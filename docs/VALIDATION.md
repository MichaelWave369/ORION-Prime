# First Vessel local verification — OP-V01

Validated with Python 3.12.16 on Linux. 39 unit/integration assertions passed; ten 72-hour scenarios (720 modeled hours) with 36 synthetic occupants. Independent review and flight validation have not occurred.

| Scenario | Breach ticks | Diagnostic ticks | Fallback ticks | First breach tick |
|---|---:|---:|---:|---:|
| nominal | 0 | 0 | 0 | — |
| hidden_sink | 0 | 55 | 0 | — |
| sensor_drift | 0 | 60 | 0 | — |
| sensor_loss | 0 | 60 | 60 | — |
| common_bias | 0 | 60 | 0 | — |
| brownout | 35 | 59 | 0 | 37 |
| scrubber | 54 | 59 | 0 | 18 |
| crop_failure | 0 | 59 | 0 | — |
| compound | 52 | 59 | 0 | 20 |
| executive_loss | 0 | 0 | 60 | — |

Maximum accounting residual across all runs: 3.092e-11 in the model's numerical units.

Brownout, scrubber failure and compound failure exceed toy limits; present responses do not mitigate these faults sufficiently. A crop fault is diagnostic but the reserve masks the immediate food impact. Common-mode bias triggers a residual, not root-cause identification. No assertion of survival, closed-loop biology, medically safe atmosphere, or real hardware response. Tests cover known breaches intentionally.

The hidden-sink report was written and reconstructed with the CLI verifier. Replay is deterministic for the same implementation/runtime and input; cross-runtime numerical compatibility is not yet verified.
