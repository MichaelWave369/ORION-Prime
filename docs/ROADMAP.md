# Operations and proposed gates

No later work is authorized by passing an earlier test. First Vessel is the merged reference implementation. First Breath and First Garden have experimental implementations; physical calibration and independent acceptance criteria remain open. Later gates are proposed.

| Gate | Operation | Deliverable and promotion evidence |
|---|---|---|
| 01 | First Vessel | inventory reference, typed gate, replay, fault cases; independent review of assumptions and accounting |
| 02 | First Breath | calibrated multi-compartment ECLSS model; mass/element and energy closure, test fixtures and uncertainty; separate controller contract |
| 03 | First Garden | executable comparative ecosystem, nutrient and transfer accounting, faults and retained failures; see [validation](FIRST-GARDEN-VALIDATION.md) |
| 04 | First Mind | fitted offline specialist and held-out evaluation retained; not promoted over nominal physics; see [validation](FIRST-MIND-VALIDATION.md) |
| 05 | First Council | nine typed specialist services, arbitration, expiring intents, deterministic conflict resolutions, spoof/replay denials |
| 06 | First Crisis | seeded fault campaigns, cascading failures, independent watchdog/fallback experiments, multi-failure coverage and unresolved hazards |
| 07 | First Assurance | incident correlation, raw audit, independent stop witnesses, fresh held-out comparisons, isolated process/journal recovery; recovery promotion gate not met |
| 08 | First Recovery | independent witness contracts, relapse tracking, common-mode challenges, integrated process replay; not promoted |
| 09 | First Witness Integrity | pinned fixture-lineage checks, independent witnesses, separate evidence and relapse decisions, forensic replay; not promoted |
| 10 | First Discriminating Observation | blinded paired trajectories, non-actuating numerical references, bounded observation selection, multirate fixture and integrated replay; not promoted |
| 11 | First Temporal Corroboration | integrated minute evolution, clock intervals, event-triggered polling and seven-chain replay; not promoted |
| 12 | First Clock Independence | simulated clock dependency graph, edge-aware short power events and independent-process replay; not promoted |
| 13 | First Relapse Association | acquisition-bound episode hypotheses, corrected duration accounting, cold evidence; not promoted |
| 14 | First Colony | simulated crew workflows, consent, accessible controls, manual authority, delayed ground communication |
| 15 | First Voyage | 369-day and accelerated mission studies, aging/spares, mission scorecards, independent replay and no hidden breaches |
| 16 | First Habitat | separately authorized, professionally assessed unoccupied non-hazardous lab testbed; no occupied/flight operation implied |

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

First Assurance is a separately scoped research comparison. The candidate is **not promoted**: it detected more episodes but declared some recoveries before the simulator's independent recovery criterion. The next recommended slice, **First Recovery**, should harden recovery witnesses and test a fresh independently designed blind benchmark with weaker and shared-failure instruments. It does not authorize First Colony or physical testing. See [First Assurance validation](FIRST-ASSURANCE-VALIDATION.md).

First Recovery adds independent observed witness requirements and exact full-process replay. Its shadow approach is **not promoted**: premature claims, delayed confirmations, and false relapse alarms remain. Next recommendation: **First Witness Integrity**, to independently test provenance across shared failures and distinguish evidence loss or bad probes from renewed physical harm on another blind campaign. This is a recommendation, not authorization to proceed or to use the system physically.

First Witness Integrity demonstrates exact cold replay through graph changes, invalidation and physical relapse. It is **not promoted**: hidden common-mode dependencies can survive fixture validation and stricter corroboration excludes genuine recovery and relapse windows. The recommended next slice is **First Discriminating Observation**: add independently designed, non-actuating reference channels and evaluate (1) how they distinguish paired worlds and (2) whether brief critical relapses remain visible. No later operation is authorized by these findings.

First Discriminating Observation tests identical telemetry from simulation pairs, where independent reference data sometimes resolves the distinction. The recovery candidate remains not promoted. The recommended next slice is **First Temporal Corroboration**, testing what evidence remains visible at short durations without making degraded observation equivalent to a physical hazard. Nothing here authorizes a later phase or an operational use.

First Temporal Corroboration separates physical state, receipt time and permissions. The minute solver exposed a cutoff that coarser integration erased; the new advisory is **not promoted**. Recommended next research only: **First Clock Independence**, with independently generated freshness challenges and fault domains, distinct sensing principles, a new blinded transient benchmark, and no reduction in safety or replay gates. [Validation](FIRST-TEMPORAL-CORROBORATION-VALIDATION.md).

First Clock Independence detects ten modeled short power interruptions in the edge-aware solver, but the sensor-to-episode decision remains **not promoted**. Recommended next research: **First Relapse Association**, with matched capture pairs, bounded detection intervals, held-out censoring controls, and explicit recurring-episode identity. See [validation](FIRST-CLOCK-INDEPENDENCE-VALIDATION.md).

First Relapse Association retained late evidence without treating it as recurrence, and separately corrected historical duration accounting without changing that evidence. The advisory remains **not promoted**: it caught no true recurrences. Recommended next research: **First Edge Witness**, testing independently acquired transitions on fresh blinded cases. [Validation](FIRST-RELAPSE-ASSOCIATION-VALIDATION.md).
