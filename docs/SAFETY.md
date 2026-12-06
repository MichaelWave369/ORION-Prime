# OP-S01 safety boundary and hazard registry

**Research simulation only. No connection to real systems. No occupied closed habitat tests.**

| Hazard | Present experiment | Required future evidence |
|---|---|---|
| Oxygen depletion / CO₂ accumulation | finite inventory, sink and scrubber faults, logged toy breaches | validated gases, independent sensors and controllers, pressure/volume/chemistry models, emergency systems |
| Water loss or contamination | recycle availability, brine accounting | microbiology, chemical validation, independent controls |
| Biological collapse | crop failure and residual | calibrated biological compartments and independent reserves |
| Power starvation | brownout and prioritized mock loads | electrical load analysis, redundant power and thermal constraints |
| Misleading telemetry | stale, duplicate, outlier, missing, common bias | independent calibration/time and diverse sensing; credible common-cause analysis |
| Executive crash | simulated outage, fallback | independently powered/qualified reflex control and watchdog |
| Unauthorized action | string issuer and bounded typed action | capability-based auth, signed proposals, expiry/replay defense, isolation and audited manual control |
| Evidence alteration | full replay, SHA-256 chain | signed independent receipts, durable checkpoints, tamper-evident external replica |
| Unmodeled hazard | explicit limits and unknowns | multidisciplinary hazard analysis, FMEA/FTA/STPA, verification and independent review |

## Authority model

- Advisory: all nine specialists; no action authority.
- Simulation executive: may issue ONLY the four typed simulated quantities.
- Simulation gate: allows only current-tick bounded executable proposals with available telemetry; denies wrong issuer, bad values, stale input, manual hold. The manual-hold check is a library test, not a connected crew override.
- Toy fallback: invoked by runner when admission fails or simulated outage occurs. It is not proven safe or truly independent.
- Physical commands (vent, pressurize, isolate, dose, fire suppress, navigate, thrust, diagnose/treat, machinery/robot motion): nonexistent API and prohibited. No approval can extend this release into physical control.
- Policy/model updates: reviewed changes only. No live self-modification.

Model breaches must remain visible. A pass in CI validates the assertions tested, not survival. Formal methods would require explicit assumptions and system-level analysis; this release makes no safety certification claim. Future work must include safe-state availability, recovery from infeasible conditions, common-mode failure, hazard-specific deadlines, and fail-independent hardware.
