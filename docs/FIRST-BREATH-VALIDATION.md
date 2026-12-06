# First Breath validation — OP-002-E01

Baseline: merged First Vessel commit 84c06041ebb346f40f9bd0f761f09d509942031a. Python 3.12.16 on Linux. 75 tests passed (39 inherited + 36 new). Ten deterministic 72-hour scenarios, totaling 720 modeled hours. Faults begin at zero-based tick 12.

| Scenario | Breach ticks | First breach tick | Flow discrepancy ticks | Fallback ticks |
|---|---:|---:|---:|---:|
| nominal | 0 | — | 0 | 0 |
| mixing_loss | 55 | 17 | 60 | 0 |
| scrubber_failure | 51 | 21 | 60 | 0 |
| electrolyzer_failure | 25 | 47 | 60 | 0 |
| water_recovery_loss | 0 | — | 60 | 0 |
| brownout | 52 | 20 | 52 | 0 |
| cooling_failure | 53 | 19 | 60 | 0 |
| leak | 36 | 36 | 60 | 0 |
| compound | 52 | 20 | 60 | 0 |
| executive_loss | 0 | — | 0 | 60 |

## Numerical accounting

| Ledger | Maximum absolute residual across 720 hours |
|---|---:|
| carbon_mol | 0.000e+00 |
| hydrogen_mol | 1.746e-10 |
| oxygen_mol | 8.731e-11 |
| nitrogen_mol | 1.455e-11 |
| electrical_kwh | 1.478e-12 |
| sensible_heat_kj | 9.313e-10 |

The compound report was generated and reconstructed by the CLI verifier from its parameters. Its chain head is `248fc7332fd104d366b80402639f5ddd958f7728b900c5d8200ee5f462e2920e`. Full replay rejects altered flow and summary fixtures.

## Additional 369-hour nominal scenario

Breaches: 182, first zero-based breach tick: 187. Violation classes: cumulative_unmet_respiration, habitat:oxygen, service:oxygen. Chain head: `229e370c100332051e2e80887fe48662e8f61907c58bac1e6f3035b534794979`.

This extended run is a finite-stock stress experiment, not a 369-day mission or survivability demonstration. The experiment runs to completion rather than suppressing violations.

Water-recovery failure creates a discrepancy before any 72-hour toy reserve breach. Full mixing loss, scrubber failure, electrolysis loss, brownout, cooling failure, leakage and compound failure breach synthetic targets. Executive-outage fallback operates for 60 ticks; its sample success does not prove safety. All data are synthetic; no real sensor calibration or physical safety validation occurred.
