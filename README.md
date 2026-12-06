# ORION-Prime

**Autonomous spacecraft and habitat intelligence.**
*Intelligence in service of life.*

ORION-Prime is a research program for a local-first, multi-intelligence spacecraft ecosystem supervisor. It is not a chatbot, a flight computer, a medical device, or a life-support controller. Its inaugural milestone, **Operation First Vessel**, is an executable, dependency-free reference simulator and a deliberately limited autonomy experiment.

> **SIMULATION ONLY.** The numbers in this repository are artificial inventory limits, not breathable-atmosphere specifications or real-world control settings. No physical interfaces exist. Do not connect this software to equipment, use it to occupy a sealed chamber, or rely on it for safety.

## First Vessel

- Hourly inventory twin: oxygen and CO₂ stores, water and recovery loss, food, simplified biomass/waste transfer, energy, unmet demand.
- Three-channel oxygen estimator, stale/duplicate rejection, outlier isolation and explicit uncertainty.
- Independent expected-versus-observed residual monitors across five quantities.
- Deterministic finite-action, worst-case four-hour lookahead over 16 actions and three hypothesized disturbances; no trained neural weights.
- Nine specialist advisory reports, including explicit abstention for navigation and medicine.
- Simulation-only authority gate and fallback on missing sensor quorum or executive outage.
- Ten reproducible fault scenarios, logged breaches, SHA-256 evidence chain and full deterministic replay.
- Cross-platform CI matrix and standard-library tests.

## Operation First Breath

An additive research simulator with multi-compartment gas dynamics, element-balanced respiration/electrolysis/CO₂ reduction, explicit water and heat ledgers, version-bound simulated intents and fault evidence. See [First Breath specification](docs/FIRST-BREATH.md) and [validation](docs/FIRST-BREATH-VALIDATION.md). This is not yet calibrated.

```sh
python -m orion.breath campaign
python -m orion.breath simulate --scenario leak --hours 72 --output breath.json
python -m orion.breath verify breath.json
```

## Operation First Garden

Synthetic crops and decomposition coupled to the First Breath plant. The Ecologist forecasts and proposes; a separate simulator gate admits or refuses before transition. See [model and limitations](docs/FIRST-GARDEN.md), [comparative evidence](docs/FIRST-GARDEN-VALIDATION.md), and the [offline report viewer](docs/first-garden-observatory.html).

```sh
python -m orion.garden simulate --mode hybrid --scenario combined --hours 72 --output garden.json
python -m orion.garden verify garden.json
python -m orion.garden campaign --full
```

The growing modes delay unmet metabolic demand in some runs, but neither sustains the simulated mission. This is not a deployment or life-support configuration.

## Operation First Mind

ORION Ecologist fits horizon-specific forecasts to synthetic First Garden missions. Ridge improved over persistence on held-out data but lost to nominal physics, so the trained model is **not promoted**. See the [offline commands and architecture](docs/FIRST-MIND.md), [validation](docs/FIRST-MIND-VALIDATION.md), and [Predictive Observatory](docs/first-mind-observatory.html). Forecasts never grant execution authority.

## Operation First Council

Nine bounded specialists explain competing synthetic plans, including explicit abstentions and refusals. Independent Guardian checks admit fixture plans only; no effects are applied. See the [Council contract](docs/FIRST-COUNCIL.md), [validation](docs/FIRST-COUNCIL-VALIDATION.md), and [offline Observatory](docs/first-council-observatory.html).

## Operation First Crisis

Seeded cascading failures, telemetry-only Council comparisons, an independent watchdog and exact isolated-process checkpoint recovery. The watchdog improved held-out detection but raised more out-of-window alarms; the approach is **not promoted**. See the [research design](docs/FIRST-CRISIS.md), [validation](docs/FIRST-CRISIS-VALIDATION.md), and [offline Observatory](docs/first-crisis-observatory.html).

## Operation First Assurance

A simulation-only incident ledger separates direct faults, persistent damage, possible cascades and uncertain observations. The new approach reduced repeated alerts but issued premature recovery claims, so it is **not promoted**. See the [experiment](docs/FIRST-ASSURANCE.md), [validation and replay instructions](docs/FIRST-ASSURANCE-VALIDATION.md), and [offline Observatory](docs/first-assurance-observatory.html). The independent monitor issues no authority.

## Operation First Recovery

Independent simulated witnesses distinguish apparent restoration from verified recovery; a separate monitor tracks relapse. Integrated cold-process replay matched the uninterrupted simulation. The verifier is **not promoted**: held-out recovery and relapse improved, but the predeclared gates did not all pass. See the [experiment](docs/FIRST-RECOVERY.md), [validation](docs/FIRST-RECOVERY-VALIDATION.md), and [offline Recovery Observatory](docs/first-recovery-observatory.html). No new authority.

## Operation First Witness Integrity

The experimental witness verifier distinguishes recorded lineage, evidence integrity and physical truth. It rejects altered fixture graphs and separates evidence loss from relapse, but hidden common dependencies and missed recoveries keep it **not promoted**. See the [design](docs/FIRST-WITNESS-INTEGRITY.md), [validation](docs/FIRST-WITNESS-INTEGRITY-VALIDATION.md), and [offline Observatory](docs/first-witness-integrity-observatory.html). No new authority.

## Operation First Discriminating Observation

Separately seeded paired worlds can produce byte-identical primary histories despite opposite latent outcomes. Simulated reference instruments resolve some of those pairs, not all. The reference-assisted recovery method is **not promoted**. See [design](docs/FIRST-DISCRIMINATING-OBSERVATION.md), [validation](docs/FIRST-DISCRIMINATING-OBSERVATION-VALIDATION.md) and the [offline Observatory](docs/first-discriminating-observation-observatory.html). Simulation only; no new authority.

## Run locally

Requires Python 3.12+; no packages or network needed after checkout.

```sh
python -m unittest discover -s tests -v
python -m orion campaign
python -m orion simulate --scenario hidden_sink --hours 72 --output mission.json
python -m orion verify mission.json
```

The optional output file must not exist. `simulate --hours 8856` explores the proposed 369-day mission, but **does not claim survival**: reserves are finite, and the model is intentionally incomplete. Breaches are reported as experiment results, not suppressed and not equivalent to CLI errors. Verification reconstructs the experiment with this code revision; a hash is not a signature or a certification.

## Architecture

```mermaid
flowchart TD
    P[Simulated plant] --> S[Sensor reconciliation]
    S --> T[State estimate and flow audit]
    T --> C[Nine specialist reports]
    T --> E[Executive lookahead]
    C -. future coordination .-> E
    E --> G[Simulation authority gate]
    G -->|admitted| P
    G -->|denied| F[Fallback model]
    F --> P
    T --> L[Evidence ledger]
    G --> L
```

The council reports are recorded but do not yet vote on or control the optimizer. Independent hardware control, watchdogs, physical isolation and an actual human override are future design requirements, not implemented safety mechanisms.

## Research and governance

- [Master architecture and seven-response synthesis](docs/MASTER-SPEC.md)
- [Advanced architecture options and research references](docs/RESEARCH.md)
- [Safety case and authority boundary](docs/SAFETY.md)
- [Nine operations roadmap and PHI369 interfaces](docs/ROADMAP.md)
- [Initial evidence](docs/VALIDATION.md)

Existing MIT license retained. No external project integration or flight qualification implied.

### First Temporal Corroboration (Operation 11)

The [temporal architecture](docs/FIRST-TEMPORAL-CORROBORATION.md) advances a separate fixed-point synthetic habitat at minute and coarser steps without interpolation. See the [validation record](docs/FIRST-TEMPORAL-CORROBORATION-VALIDATION.md) and [offline read-only station](docs/first-temporal-corroboration-observatory.html). The observer is **not promoted**; this adds no execution authority.

### First Clock Independence (Operation 12)

[Research design](docs/FIRST-CLOCK-INDEPENDENCE.md), [results and replay](docs/FIRST-CLOCK-INDEPENDENCE-VALIDATION.md), and the [read-only offline Observatory](docs/first-clock-independence-observatory.html) cover clock lineage, subminute synthetic power-loss experiments and exact checkpoint replay. No advisory is promoted and no execution authority is created.

### First Relapse Association (Operation 13)

[Design](docs/FIRST-RELAPSE-ASSOCIATION.md), [validation and replay](docs/FIRST-RELAPSE-ASSOCIATION-VALIDATION.md), and the [offline, read-only Observatory](docs/first-relapse-association-observatory.html) separate evaluator episodes, receipt and capture time, and competing incident hypotheses. Simulation only; no promotion or authority.
