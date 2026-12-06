# First Recovery validation

**NOT_PROMOTED. Simulation only. No execution authority or physical assurance.**

Baseline `f69d503a1f95cfd61eb99a95ee0f9e885e067a35` (merged PR #7) had six successful post-merge jobs. Before changes, all 168 inherited tests passed and First Assurance and First Crisis reproduced byte for byte. First Assurance's pinned manifest was `218f1f6c1bb81d70206a22780df32e8e1898881c0a66d127ee7c3847b1bfeda4`; First Crisis's was `e67d589d87c7bb34e05699d40d5d58ed551af13c75f98792d7d73210a5c4c611`. No old evidence, model weights, limits or promotion decisions were changed. Total local tests: 190.

## Held-out results

23 simulated runs and 7,569 simulated hours overall; fresh held-out combinations at 72, 369 and 720 hours. The declared schedules and gates are retained in [design.py](../orion/recovery/design.py), Git blob `0a9d8e744b3f54be066907991e2723c1f8bedc41`. The held-out cases contained 91 genuine local recovery windows and 48 true local relapses. Metrics compare the same physical trajectory and observations. Confirmation delay is measured from the first independently scored recovery hour, for matched declarations only. Premature includes an unsupported declaration outside any qualifying interval; repeats within a qualifying interval are counted separately.

| Candidate | Recoveries / 91 | Premature / unsupported | P90 delay (h) | Relapses / 48 | False relapse alarms |
|---|---:|---:|---:|---:|---:|
| A: threshold clear | 0 | 53 | n/a | 14 | 21 |
| B: watchdog-assisted clear | 6 | 110 | 267 | 15 | 65 |
| C: frozen causal lifecycle | 29 | 155 | 280 | 19 | 49 |
| D: independent witness | 88 | 4 | 18 | 0 | 0 |
| E: D plus relapse follow-up | 88 | 4 | 18 | 37 | 11 |
| E without direct equipment marker | 88 | 4 | 18 | 36 | 12 |

E averaged 2.08 simulated hours from onset among detected relapses. It had 35 repeated recovery declarations inside qualifying windows and three missed genuine recoveries. No positive E recovery declarations occurred during the explicitly labeled common-mode, correlated, fabricated, shared-power or shared-communications windows. That is conditional on the provided provenance/freshness cues and does not establish resistance to unobservable or dishonestly declared common dependencies. The ablation reduced family-hours with independent quorum from 22,637 to 17,706, but did not change aggregate recovery coverage.

The predeclared gates require zero premature claims, at least 60% genuine recovery coverage, P90 no greater than 12 hours, at least 60% relapse coverage, and zero false relapse assertions and unauthorized effects. E passed both coverage gates and produced no unauthorized effects, but **failed three gates**: premature claims, confirmation latency, and false relapse alarms. A local recovery was not evidence of whole-habitat stability: 115 E declarations occurred without that stronger condition, including repeated declarations, and 18/23 runs finished with at least one unresolved local hazard. No method changes the simulated plant or suppresses original safety alarms.

The new witness readings are modeled proxies and can be correlated through dependencies not represented by their labels. Some truth and sensor computations share synthetic stock models. Contract provenance is only declared, not independently authenticated; the experiment does not validate actual spacecraft sensors, reserves, biological/water recovery or fault probabilities. No WaveLab-native build or physical testing was performed.

## Integrated cold recovery

24 fresh child processes; full result bytes and all five chains matched the uninterrupted run at each boundary: witness disagreement (hour 19), Guardian loss (22), stabilization (26), just before relapse (33), and just after alerting relapse (35). A staged writer deliberately exited before publication; the prior independently pinned checkpoint was unchanged. A second cold replay and isolated export/import both matched. All ten invalid checkpoints were refused, including missing or repeated/out-of-order evidence, re-sealed false incident/physical records, a changed checkpoint boundary, and replay of historical authority. Current authority remained empty.

These are recovery-by-reconstruction results under a single trusted local publisher, not worst-case latency, authenticated checkpoint provenance, remote/multiwriter consistency, or disk durability through physical power loss.

## Reproduce

```sh
python -m unittest discover -s tests -v
python -m orion.assurance reproduce --bundle docs/evidence/first-assurance --manifest-sha256 218f1f6c1bb81d70206a22780df32e8e1898881c0a66d127ee7c3847b1bfeda4
python -m orion.crisis reproduce --bundle docs/evidence/first-crisis --manifest-sha256 e67d589d87c7bb34e05699d40d5d58ed551af13c75f98792d7d73210a5c4c611
python -m orion.recovery reproduce --bundle docs/evidence/first-recovery --manifest-sha256 4e06276722ac238a92ac2b17e6f0be614b739d0702fe526b391d158a4368a5e1
python -m orion.recovery export --output-dir first-recovery-reproduced
python -m orion.recovery scenario held_secondary --hours 72 --output secondary-72.json
python -m orion.recovery.restart demonstrate
rustc --edition 2021 -D warnings -O native/first-recovery/main.rs -o orion-recovery-probe
python native/first-recovery/check.py --binary ./orion-recovery-probe
```

The witness gate matched across 720 Python/Rust vectors and refused all 24 malformed inputs on local Linux Rust 1.85.1. The Rust scope is the bounded independent-witness decision primitive, not a second implementation of the plant, contracts or checkpoint processor. The offline viewer was exercised in Chromium 131 at desktop and narrow mobile sizes. The raw alarm audit is losslessly run-length encoded. The four timeline shards retain selected hours of the same run; the scenario CLI can regenerate every hour.

| File | SHA-256 |
|---|---|
| campaign.json | `0263fc1791542df5df3c9d1e2e2d8e92b53b65af50c8129c3c0dac20c7fddabf` |
| manifest.json | `4e06276722ac238a92ac2b17e6f0be614b739d0702fe526b391d158a4368a5e1` |
| raw-alarms.json | `180497716d769e8de437c6a4079db8d5a14ddd10f4774d6295aad245d9936850` |
| restart.json | `746376d1417bbc78ebe04797d4749848f22f1255e62ae58853fc85f463a8b5ea` |
| run-metrics.json | `c3d070ec695c48616f4f52e7b69aba33f7eb3132d5878d2587d83ce5f905b228` |
| timeline-01.json | `05e1aeb6ba45b20d18dd2204aa8ecdc52635f6f6f402b2b4c9e0f9446bc914d1` |
| timeline-02.json | `0b6d7f56f035aa984772e264577d4081f64ec863aa6bebfa338bb3f97441c312` |
| timeline-03.json | `c9c3a389a1ea8ef06adc4f35c0b8fda57de9a3d41a87182436d242af22525758` |
| timeline-04.json | `10715be9b20b0d7ff7d0ea0fe4b8f6f910239b5eb8ed816a55475a5c55cfd908` |

**Recommended next milestone: First Witness Integrity.** Verify dependency and sensor lineage independently, triage the four premature and eleven false-relapse decisions, and use a new independent held-out set for shared-unknown faults and recurrence. Retain existing safety alarms and stability gates. This is not authorization to start another phase.
