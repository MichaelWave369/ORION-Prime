# ORION-Prime master specification — OP-001 v0.1
Status: proposed architecture, executable simulation subset. Not approved for deployment. Founder: Michael Wave / PHI369 Labs. No source document included in this public repository.

## Synthesis of the seven supplied responses

The seven responses converge on a layered hybrid system, but differ in their emphases. The numbering below follows document order; it does not infer model identities.

| Response | Principal contribution | ORION-Prime decision | State |
|---|---|---|---|
| 1 | Fault-tolerant compute, neuro-symbolic authority, specialist agents | Separate intent from execution; future independently qualified hardware | gate prototype only |
| 2 | Biosphere 2 lessons, residual drift/mass accounting, verification gates | Inventory identities, persistent unexplained-flow alerts, failed runs retained | implemented at toy fidelity |
| 3 | Reflex/process/supervisory/reasoning hierarchy, redundancy | Explicit synthetic fallback; LLM never in hard loop | simulation prototype |
| 4 | Multimodal perception, physics-informed ML, MPC/RL, analog data, human factors | Compare uncertainty-aware algorithms against deterministic baselines | lookahead baseline only |
| 5 | Coupled physico-chemical and biological loops, FDIR, what-if trials | Model resources and inject faults; distinguish residual from root cause | simplified inventories only |
| 6 | Offline edge compute, radiation effects, Kalman fusion, crew override | No runtime network dependence; independent channel vote; future diverse sensors | oxygen vote only |
| 7 | Nine intelligences, PHI369 ecosystem integration, 36 people / 369 days | Adopt ORION-Prime name, domain registry and nine-gate roadmap | advisory reports, no real integrations |

Corrections: the ISS 98% recovery milestone is a demonstrated condition, not a universal availability guarantee; Sabatier consumes CO₂ and hydrogen and returns water, rather than directly producing oxygen; TMR does not solve correlated faults, Byzantine tolerance is not equivalent to automatic safe failover, and neither a symbolic rule nor a formally verified algorithm automatically proves a whole habitat safe. Unsupervised online model changes are not authorized. The suggested occupied sealed experiments and combustion-based simulated metabolic loads are **not adopted**. Physical work requires separate professional safety assessment, independent interlocks, and explicit authorization.

## Mission invariants

1. Human life, dignity and meaningful override outrank optimization.
2. No planner, model or agent has unrestricted actuation privileges.
3. Missing, stale and contradictory evidence is a distinct state, never silently nominal.
4. Model uncertainties and unexplained imbalances must be observable.
5. Conservation and resource exhaustion are explicit; no implicit infinite reserve.
6. Decisions are attributable, bounded, reviewable and reproducible where deterministic.
7. No agent can expand its authority, rewrite limits or install its own model.
8. A disconnected or failed executive must not disable independently engineered reflexes.
9. No inference of physical or flight readiness from simulation success.

## Target architecture (not implemented unless marked)

| Plane | Contents | Authority |
|---|---|---|
| Plant | ECLSS, storage, water/waste, food, power, thermal, sensors, robotics | Physical hardware only after qualification |
| Reflex | Independent watchdogs, deterministic interlocks, isolation, reviewed fallback | Highest priority; no neural model |
| State | Time, units, provenance, calibration, measurement covariance, voting, digital twin | Read-only estimates; distinguish observed and predicted |
| Prediction | Model ensembles, system identification, forecasts, residual tests, FDIR | Advice only |
| Executive | Mission scheduling, hierarchical constrained MPC, resource allocation, nine specialists | Typed, expiring proposals |
| Assurance | Runtime assurance, command validation, hazard-specific control allocation | Independent admit/reject, never free-form text |
| Crew | Local UI, accessible alerts, procedures, manual control, incident review | Validated human authority |
| Evidence | Immutable-in-practice append log, checkpoints, deterministic replay, signed provenance | No actuation |
| Infrastructure | Diverse controllers, isolated partitions, redundant power/time/bus, offline inference | Least privilege |

### Nine specialist domains

| Domain | First Vessel | Target |
|---|---|---|
| Navigator | abstains | ephemerides, trajectories, fuel and maneuver proposals; separate GN&C authority |
| LifeSupport | O₂ estimate and CO₂ inventory | atmosphere, water, pressure, humidity, thermal and contaminant management |
| Ecologist | toy biomass | compartment dynamics, photosynthesis, nutrient and pathogen monitoring |
| Engineer | residual summary | equipment prognostics, spares, robotics and repair planning |
| Energy | battery inventory | generation, storage, thermal coupling and load optimization |
| Medic | abstains | consent-based wellness and crew support; no autonomous diagnosis/treatment |
| Quartermaster | inventory | logistics, spare parts, resource forecasts and manufacturing |
| Guardian | diagnostics and boundary | containment, cyber integrity, hazard evaluation, watchdog assurance |
| Scientist | research advice | experiment design, uncertainty quantification, data quality |

## Reference simulation model

One-hour ticks, one synthetic compartment, default 36 notional crew, no atmosphere volume or partial pressure. All masses kg, energy kWh. Crew oxygen use, emitted CO₂, water consumption, and dry food consumption are illustrative workload assumptions (not crew provisioning standards). The O₂ reserve is finite, captured CO₂ accumulates, 98% of processed water moves to the clean store and 2% to brine. Greywater handling assumes all drinking water returns to the model; this is only an abstraction. Organic mass transfers food -> waste -> biomass -> food; it is not a biochemical or stoichiometric model. There is no recycling of oxygen or CO₂ through crops in this version. Electricity from an external source is curtailed by storage headroom; base load then oxygen, scrubber, recycling, and crop demands share available energy. Unmet crew inventory demands are counted; base load unmet is not separately tracked.

Accounting identities: oxygen inventory plus cumulative consumed and lost oxygen; emitted CO₂ removed from total captured and cabin inventory; total water pools; total modeled organic pools; battery plus cumulative consumed minus generated energy. Cross-species element conservation is **not** established. Gas thresholds are not physiological safety limits.

Oxygen telemetry alone is fault-injected; other monitored quantities have perfect synthetic observations. The audit compares one-step nominal prediction with observation; absolute and accumulated residual alarms are deliberately simple heuristics, not calibrated probabilities. The estimator may be fooled by correlated faults; residuals may flag some but not all correlated errors. The model cannot establish causality. Diagnostics do not change the safety envelope.

At each tick the executive evaluates 16 fixed actions under three synthetic disturbances for four ticks. It minimizes worst-case heuristic penalties plus resource costs; this is a constrained discrete planning baseline, not continuous MPC, proof of robust stability, or trained AI. The gate validates identity string, current tick, telemetry availability and action bounds. No cryptographic identity, durable lease, true independent process or formal invariant proof is present. The fallback is a toy baseline, not a guaranteed safe state. The evidence contains simulated ground truth for research, never used as a substitute for a valid O₂ estimate in the normal planner.

## Evidence and acceptance

First Vessel acceptance concerns executable reproducibility, inventory accounting, boundary refusal and honest disclosure of simulated limit violations only. It does not require every arbitrary fault to be survivable. A regression suite checks both successes and known unmitigated failures. See validation and roadmap; promotion to later gates requires new evidence and independent review.

## First Garden implementation checkpoint

The additive `orion.garden` experiment couples a conservative synthetic biological subsystem to First Breath without changing either earlier reference. Three matched initial-state modes use explicitly different resource regeneration paths. The Ecologist's proposal, authority decision, numerical transition and evidence replay are separate. The retained trials include failures and do not establish indefinite sustainability, hardware suitability or physical safety. See [First Garden](FIRST-GARDEN.md) and [comparative evidence](FIRST-GARDEN-VALIDATION.md).

## First Mind implementation checkpoint

The [First Mind pipeline](FIRST-MIND.md) separates synthetic observations,
model fit, empirical interval calibration, held-out evaluation, and the
read-only advisory envelope. The learned model is not promoted; the
deterministic Garden authority gate is unchanged. Counterfactuals are
separate simulator experiments, not learned recommendations or requests for
permission. A future council interface may carry evidence and abstentions
without treating a model output as a grant.

## First Council implementation checkpoint

[First Council](FIRST-COUNCIL.md) adds a synthetic-only coordination layer:
immutable world evidence, bounded proposals, deterministic primary/shadow
ranking, an independent Guardian, and exact decision receipts. A test-only
operator fixture can admit a plan but never cause an effect. This local
contract borrows Vibe's separation of intent, policy and approval without
claiming Vibe interoperability. First Mind's checkpoints and policy stay
unchanged; the separate equal-telemetry hybrid was not promoted.

## First Crisis implementation checkpoint

[First Crisis](FIRST-CRISIS.md) keeps authoritative synthetic truth distinct
from common observed packets, deterministic threshold alarms, Council shadow
hypotheses, an independent bounded watchdog, and exact restart evidence.
Process recovery resumes only the existing simulation; no historical fixture
approval can regain authority. The research variants are not promoted and
the simulation's existing safety gates remain unchanged.

## First Assurance: distinct evidence and authority paths

The additive Python reference under `orion/assurance` runs one inherited simulated plant with compiled fault fixtures and a separate residual-burden state. A shared observation packet reaches frozen threshold, Council-shadow, watchdog-assisted and causal diagnostic projections. The incident reducer records categorical hypotheses, contradictions, evidence references and recovery-window observations. Raw alarms bypass correlation and remain in the audit. A separate deterministic monitor consumes independent interlocks and transport witnesses; its isolated Rust implementation is parity-tested. The synthetic incident-journal cold-process exercise uses a separate fixture schema and never reactivates historical receipts. Neither path controls the plant, grants authority, or changes environmental limits. See [First Assurance](FIRST-ASSURANCE.md).

## First Recovery: evidence is not restoration

The Python `orion.recovery` layer adds a synthetic residual state and separates inherited deterministic limit alarms from local diagnostic and relapse decisions. Research contracts require a pinned snapshot window with all nine channels fresh and a quorum of declared independent dependency groups; they confer no effects or authority. The native parity probe is only the witness gate, not the whole verifier. The cold-process test verifies the complete integrated prefix and continues from the reconstructed Python generator, comparing the physical, observation, incident, raw-alarm and recovery chains with an uninterrupted process. See [First Recovery](FIRST-RECOVERY.md).

## First Witness Integrity: declared ancestry versus fixture and physical truth

The additive `orion.witness` layer consumes sequenced, content-digested frames with sensor, origin, power, communication, controller, calibration and algorithm/model ancestry. A separately constructed synthetic fixture registry constrains allowed graph and channel-source bindings. The native graph primitive detects cycles and computes transitive shared ancestry; it does not authenticate measurements. The observational verdict, historical raw alarms, simulated physical truth and E recovery/relapse assessment remain separate. The integrated cold replay extends the inherited physical, incident, recovery and raw-alarm chain set with packet, witness-lineage and integrity evidence. See [First Witness Integrity](FIRST-WITNESS-INTEGRITY.md).

## First Discriminating Observation: finite alternatives and metrology

The additive `orion.discrimination` layer uses a two-element set of physically plausible local hypotheses. It records primary and numeric reference observations, declared dependency and calibration, verified primary fixture lineage and latent truth in separate evaluation layers. Selection ranks existing simulated readouts using prospective separation, cost, weighted mission relevance, declared latency and shared dependencies; it has no actuator or execution interface. Cold replay extends the pinned prefix with a separate observation-selection chain. The separate quarter-hour fixture evolves its own stock every substep; it is not an interpolation of hourly ORION or an integrated native subhour plant. See [the Phase 10 design](FIRST-DISCRIMINATING-OBSERVATION.md).

## Clock-domain assurance and subminute power research

[First Clock Independence](FIRST-CLOCK-INDEPENDENCE.md) adds an explicit synthetic feeder and service buffer on the inherited minute habitat. Timestamp qualification, lineage overlap, uncertainty and event-to-episode matching remain a separate non-actuating layer. Edge-known integration schedules are evaluator-only; the candidate receives only delivered observations. Neither exact conservation nor declared disjoint clocks proves real hardware behavior, physical independence or readiness. See [validation](FIRST-CLOCK-INDEPENDENCE-VALIDATION.md).

## Acquisition-bound incident association

[First Relapse Association](FIRST-RELAPSE-ASSOCIATION.md) separates stable evaluator episodes from candidate incident hypotheses and capture from delivery. Corroboration never grants control authority. A record match is not proof of a physical recurrence. See [validation](FIRST-RELAPSE-ASSOCIATION-VALIDATION.md).
