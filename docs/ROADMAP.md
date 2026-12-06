# Nine operations — proposed gates

No later work is authorized by passing an earlier test. First Vessel is the merged reference implementation. First Breath and First Garden have experimental implementations; physical calibration and independent acceptance criteria remain open. Later gates are proposed.

| Gate | Operation | Deliverable and promotion evidence |
|---|---|---|
| 01 | First Vessel | inventory reference, typed gate, replay, fault cases; independent review of assumptions and accounting |
| 02 | First Breath | calibrated multi-compartment ECLSS model; mass/element and energy closure, test fixtures and uncertainty; separate controller contract |
| 03 | First Garden | executable comparative ecosystem, nutrient and transfer accounting, faults and retained failures; see [validation](FIRST-GARDEN-VALIDATION.md) |
| 04 | First Mind | fitted offline specialist and held-out evaluation retained; not promoted over nominal physics; see [validation](FIRST-MIND-VALIDATION.md) |
| 05 | First Council | nine typed specialist services, arbitration, expiring intents, deterministic conflict resolutions, spoof/replay denials |
| 06 | First Crisis | seeded fault campaigns, cascading failures, independent watchdog/fallback experiments, multi-failure coverage and unresolved hazards |
| 07 | First Colony | simulated crew workflows, consent, accessible controls, manual authority, delayed ground communication |
| 08 | First Voyage | 369-day and accelerated mission studies, aging/spares, mission scorecards, independent replay and no hidden breaches |
| 09 | First Habitat | separately authorized, professionally assessed unoccupied non-hazardous lab testbed; no occupied/flight operation implied |

## Proposed PHI369 boundaries

The mappings are conceptual contracts, not claims about present repository capabilities. Inspect each exact revision before starting integration; use adapters and negative tests.

| Project | Potential interface |
|---|---|
| PhiOS / PhiKernel | isolated process/runtime boundary, never claim native flight or hard real-time qualification |
| PhiBot Model Foundry | offline specialist models with explicit model/weights identity and typed outputs |
| Vibe | shared intent, proposal agreement, independently verified policy and receipt |
| PhiMemory9 | indexed read-only history and provenance |
| PhiGenesis | durable work and replay/checkpoint contracts |
| Agentora | bounded specialist execution and recovery |
| PhiVital369 | health telemetry for computation (different from crew health) |
| PhiMatrix | astronomical/environmental data with validity metadata |
| PhiNomadHAHS | habitat model and compartment design artifacts |
| CIVILLAX | synthetic crew/civilization scenarios |
| PhiGPU | optional accelerated batched inference/rollouts |
| Parallax Watchtower | read-only observatory views |
| Equitas369 | governance proposals, never an automatic permission grant |
| PhiDote | provenance and poisoning tests for model input |

## Next engineering slice: Rust differential core

The simulators retain the tested Python 3.12 standard-library reference. WaveLab's compiler was observed in the First Garden preflight, not used for a build. The planned Rust core needs unit types, validated telemetry schema, separate assurance process, deterministic numerical contract, golden fixtures, and cross-platform tests. Keep the reference implementation until differential tests pass. No claim of Rust implementation or physical independence today. For First Mind, define a held-out forecast benchmark and require non-trained baseline comparison and calibrated uncertainty before claiming improvement.

First Mind adds a separate Rust raw score parity experiment only. It does not implement a Rust plant, inference authority, or a product integration. A future First Council phase still requires separate review.

First Council adds a deterministic plan-only experiment and a shadow ranking alternative. Guardian refusal, exact evidence and unknown states stay separate from authority. The equal-telemetry forecasting follow-up did not promote a learned model. See [First Council](FIRST-COUNCIL.md) and [its validation](FIRST-COUNCIL-VALIDATION.md).

First Crisis adds nine fault families, shadow comparison, watchdog parity and exact cold restart of the simulation. Its monitoring variant was not promoted. See [First Crisis validation](FIRST-CRISIS-VALIDATION.md). Further assurance experiments require separate review.
