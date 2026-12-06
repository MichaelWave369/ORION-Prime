# First Witness Integrity validation

**NOT_PROMOTED. Simulation only. No launch, actuation, permissions, or physical validation.**

The inherited base is `fae6501094ad2f80182000046fb28f5bfa972a76` (merged PR #8). Its six post-merge CI checks passed. Before implementation, all 190 inherited tests passed; First Recovery, First Assurance and First Crisis reproduced byte for byte against their pinned manifests. All 215 tests passed locally after implementation. No historical evidence, environment limits, model weights, or promotion decisions were changed.

## Forensic replay, not held-out data

The phase-08 analysis uses its exact pinned program/manifest and matches its physical, incident, recovery and raw audit chains. The [machine-readable forensic report](evidence/first-witness-integrity/forensics.json) reproduces four premature recovery claims, 11 false relapse alerts, 11 missed true relapses, three missed true recovery windows, and 35 repeated confirmations. All four premature cases were thermal; six clean-looking samples did not establish physically ready state. Ten of the 11 missed relapse intervals lasted just one tick; two of the three missed recovery windows were single-tick windows. Nine matched confirmations exceeded 12 hours; matched P90 was 18 hours. Dependence-collapse events were present in every late example, but that association is not a causal isolation experiment.

## Fresh comparative benchmark

25 runs, 8,010 simulated hours; 72/369/720-hour horizons; separate controls, development, held-out and dedicated unknown-dependency combinations. [Frozen design](../orion/witness/design.py) Git blob `e66c95c1c7b00660770dd152d88be3ab7de5ad0d`. Held-out scores pool the ordinary and unknown-dependency partitions. All candidates use the same authoritative plant and common observation packet; original algorithms differ in which fields they consume. These are not the older campaign's scores.

| Candidate | Genuine recoveries / 114 | Premature or unsupported | Repeated confirmations | Matched delay P90 (h) | True relapses / 63 | False relapse alerts |
|---|---:|---:|---:|---:|---:|---:|
| A: frozen threshold recovery | 1 | 70 | 0 | 129 | 24 | 19 |
| B: frozen First Assurance reducer | 15 | 129 | 1 | 29 | 28 | 37 |
| C: frozen First Recovery witnesses + follow-up | 114 | 48 | 14 | 11 | 49 | 46 |
| D: validated fixture ancestry | 114 | 48 | 14 | 17 | 61 | 34 |
| E: explicit evidence-loss/relapse split | 64 | 36 | 0 | 11 | 22 | 17 |
| E without registry trust anchor | 0 | 0 | 0 | n/a | 0 | 0 |

Compared with C on these same cases, E reduced premature claims, duplicate confirmations and false relapse assertions, and passed the latency gate on matched recoveries. It still **failed** zero-premature, minimum 60% true recovery coverage, minimum 60% true relapse coverage, zero-false-relapse and zero-false-independence gates. E missed 21 critical-family physical relapse windows. This is an advisory metric, not a lost deterministic alarm: 3,984 raw critical-family alarm-ticks were retained, with zero suppression or unauthorized effects. 20 runs finished with unresolved local hazards.

Out of 2,670 fixture-labeled observable corruption family-hours, 2,670 were flagged as evidence loss or invalidity. There were 1,145 such hours without a local physical hazard; the explicit evidence states classified all as loss/degradation/conflict rather than confirmed hazard. Absence of a hazard in this specific scorer is not a proof of future safety. Of 1,770 shared-dependency family-hours, 930 were detected but **none of the 840 intentionally hidden shared family-hours** were detected; apparent independence was accepted despite the common origin. In ostensibly intact unsullied family-hours, 210 of 24,120 failed the independence gate (0.87%), including gaps after a corrupted run. Fixture provenance was structurally complete for 26,220 of 27,630 family-hours. No E claim remained active on an explicitly observed integrity-loss tick. The paired indistinguishable snapshot has one identical candidate packet for two opposite synthetic physical labels; it does not claim a pair of physical trajectories were independently run at that point. Keep all paired physical conclusions unverified.

The prior registry is computed separately from each frame, but an unmodeled common physical dependency can preserve both the registry match and the frame digest. This is why hash validity, declared ancestry, recorded fixture verification and physical truth are separate. The simulated instrument and lineage labels are not calibrated or independently authenticated physical paths. E's stricter corroboration and once-per-confirmed-cycle dedup can miss brief, single-signal or incompletely witnessed genuine relapses; recommendations should not be wired into control policy.

## Cold recovery

37 real child-process invocations, seven integrated cold routes, exact resumed/uninterrupted result bytes and all seven matching evidence chains (physical, incident, raw alarms, recovery, packet, witness lineage and integrity). Captured changing graph, shared controller, Guardian loss, last verified recovery, suspected/corroborated relapse and explicit evidence invalidation without physical relapse. The interrupted writer left its previous checkpoint intact. All 18 malformed, modified, or re-sealed alternatives were refused. Historical authorization remained inert. Replay reconstructs a pinned prefix with a single trusted local process and continues from it, not from opaque mutable persisted objects; it does not establish power-loss durability, authentication, multiwriter behavior or physical safety.

The Rust graph primitive passed 252 parity inputs with Python (193 valid, 59 cycle refusals), plus all 21 malformed transport refusals, on local Linux rustc 1.85.1. It is not a second physics or recovery implementation. No WaveLab native or physical testing was done.

## Reproduce and inspect

```sh
python -m unittest discover -s tests -v
python -m orion.recovery reproduce --bundle docs/evidence/first-recovery --manifest-sha256 4e06276722ac238a92ac2b17e6f0be614b739d0702fe526b391d158a4368a5e1
python -m orion.assurance reproduce --bundle docs/evidence/first-assurance --manifest-sha256 218f1f6c1bb81d70206a22780df32e8e1898881c0a66d127ee7c3847b1bfeda4
python -m orion.crisis reproduce --bundle docs/evidence/first-crisis --manifest-sha256 e67d589d87c7bb34e05699d40d5d58ed551af13c75f98792d7d73210a5c4c611
python -m orion.witness reproduce --bundle docs/evidence/first-witness-integrity --manifest-sha256 9b3350f455f6d0ce3e937424f845214ae91bc3884d8536e81b54bb8c4fd91f3c
python -m orion.witness export --output-dir first-witness-reproduced
python -m orion.witness scenario held_boundary --hours 72 --output boundary-72.json
python -m orion.witness.restart demonstrate
rustc --edition 2021 -D warnings -O native/first-witness-integrity/main.rs -o orion-witness-probe
python native/first-witness-integrity/check.py --binary ./orion-witness-probe
```

Inspect [the evidence manifest](evidence/first-witness-integrity/manifest.json) for all constituent SHA-256 values and exact byte sizes. Timeline files are selected hours; the scenario command produces all hours. The read-only viewer accepts campaign, timeline, audit, forensic and restart JSON and intentionally does not verify cryptographic authenticity.

**Next milestone recommendation: First Discriminating Observation.** Add independently designed, non-actuating reference channels and a fresh blinded paired-world study. Only then test whether fewer brief critical relapses are missed without making speculative claims about evidence loss. No new execution or subsequent operation is authorized.
