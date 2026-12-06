# Nine operations — proposed gates

No later work is authorized by passing an earlier test. First Vessel is the merged reference implementation. First Breath has an experimental multi-compartment implementation under review; its physical calibration and independent acceptance criteria remain open. Later gates are proposed.

| Gate | Operation | Deliverable and promotion evidence |
|---|---|---|
| 01 | First Vessel | inventory reference, typed gate, replay, fault cases; independent review of assumptions and accounting |
| 02 | First Breath | calibrated multi-compartment ECLSS model; mass/element and energy closure, test fixtures and uncertainty; separate controller contract |
| 03 | First Garden | biological compartments, nutrient/contaminant accounting, diverse ecological disturbances, independent stored-resource baseline |
| 04 | First Mind | offline forecast/diagnostic specialist, versioned datasets, held-out fault families, model cards, comparative baseline |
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

The founding executable uses Python 3.12 standard library because that is available for validation in the founding environment; Rust toolchain was not installed. The planned Rust core needs unit types, validated telemetry schema, separate assurance process, deterministic numerical contract, golden fixtures, and cross-platform tests. Keep the reference implementation until differential tests pass. No claim of Rust implementation or physical independence today.
