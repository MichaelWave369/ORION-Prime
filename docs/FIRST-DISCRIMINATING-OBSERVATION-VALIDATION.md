# First Discriminating Observation validation

**NOT_PROMOTED. Simulation only. No operational or physical authority.**

Baseline `c31f92701854fc497b2d87d6e87230548df4226c` (merged PR #9) had all six successful post-merge CI jobs. Before implementation all 215 inherited tests passed, and First Witness Integrity, First Recovery, First Assurance and First Crisis independently matched their retained files byte for byte. The First Witness manifest was pinned to `9b3350f455f6d0ce3e937424f845214ae91bc3884d8536e81b54bb8c4fd91f3c`. No inherited evidence, limit, model weight, or promotion disposition changed. All 241 local tests passed after implementation.

## Paired-world laboratory

60 independently simulated, blinded pairs (120 trajectories) across six contrast families. In 48 pairs, candidate-visible histories were byte-identical despite opposite evaluator states; the 12 deliberately inexact primary histories are retained and are not counted as indistinguishable. The diagnostic receives no seed, case identifier, pair identity, absolute time or latent label. The frozen observable-only rule C resolved all 12 inexact pairs and abstained on all 48 exact pairs. D's point-reference rule resolved 36 pairs overall, including 24 exact pairs; it can overlook interval uncertainty, even though no incorrect confident classifications happened in this particular paired set. E's bounded interval rule resolved 24/60 pairs overall, including **12/48 exact pairs**; it retained ambiguity on the other 36 exact pairs because the reference was missing, compromised or inconclusive. E made zero confident errors here, but failed the 70% overall or 60% reference-available resolution research gates (40% and 50%). This does not imply zero errors in the multi-hour study.

## Fresh mission comparison

25 simulation runs and 8,010 modeled hours (72/369/720h). Frozen [scenario and scoring design](../orion/discrimination/design.py) Git blob `ddba809657fbdae935b9a71bb16be3d5837b4a1b`; [adviser](../orion/discrimination/adviser.py) Git blob `d25e21fb62adebf7b8f4a6bfba38368944501f61`. The mission scores pool fresh held-out and reference-compromise partitions, not development/controls or paired-study results. D and E had additional observations; A/B/C did not. All five shared the same physical path and untouched deterministic raw alarms.

| Approach | Confirmed / 99 | Premature | P90 delay, matched (sim h) | Found / 49 relapses | False relapses |
|---|---:|---:|---:|---:|---:|
| A: frozen First Recovery | 95 | 56 | 1 | 16 | 65 |
| B: frozen First Witness Integrity | 64 | 55 | 7 | 10 | 50 |
| C: primary-only hypothesis set | 0 | 0 | n/a | 0 | 0 |
| D: fixed references | 41 | 25 | 5 | 6 | 17 |
| E: budgeted observations | 50 | 33 | 21 | 5 | 31 |
| E with no references | 0 | 0 | n/a | 0 | 0 |
| E with extra reference compromise | 50 | 44 | 21 | 6 | 41 |

D consumed 55,260 reference reads costing 276,300 fictional credits. E consumed 5,663 reads costing 24,926 credits and made 2,286 credited binary hypothesis contractions using references (D: 15,975). These are not verified gains about the physical world; the mission experiment counted 571 wrong singleton assessments from E across 5,180 singleton family-hours. Two of 1,170 hidden common-mode family-hours were flagged; 1,168 retained false independence. 570 of 10,785 affected reference-channel hours were detected from fixture-visible qualification. E found only 4/26 critical physical relapse episodes and none of the four brief relapse episodes in the main held-out collection. All 3,479 raw deterministic critical alarm family-hours remained in the separate raw audit. 18/25 runs ended with at least one unresolved local hazard. No mode applied an action, modified a limit or admitted authority.

D/E improved observed recovery coverage over conservative C but not over the frozen witness verifier A; E's 50/99 confirmations and 5/49 relapses fail the respective 60% minima. E also fails zero-premature, zero-false-relapse, 12-hour P90, false independence, and the noted paired-resolution gates. In the reference-compromise partition, E confirmed 18/33 recoveries with 12 premature claims; the extra-compromise ablation added three premature claims. Missing/stale/unbound records can be refused, but miscalibrated or physically dependent measurements that look trustworthy can still support incorrect conclusions.

## Subhour experiment and process replay

The quarter-hour stock fixture evolved at all substeps: hourly readings found 7/12 episodes at 96 simulated observation credits; quarter-hour readings found 12/12 at 384; event-advised readings found 12/12 at 153 including inexpensive polling. Those are costs in one isolated, idealized fixture. No native subhour result is claimed for the inherited hourly plant.

42 fresh child process invocations and seven actual integrated cold checkpoints matched uninterrupted bytes and all eight chains, including lineage, integrity and observation selection. Observed checkpoints covered ambiguity, missing or unbound reference measurement, lineage change, Guardian loss, selection ablation and a real simulated one-tick relapse which the candidate missed. All 24 altered attempts were refused, including changed measurement or dependency data under a re-sealed envelope, missing or out-of-order evidence, and replayed authority. A deliberately interrupted publisher left the prior prefix intact. Distinct processes verify and reconstruct a pinned prefix before continuation; no live equipment, restored authority, multiwriter/durable power-loss guarantee, or authenticated provenance.

Rust 1.85.1 on Linux matched Python on 509 normal or boundary observation-equivalence and reference-ranking vectors and refused all 25 malformed records. No WaveLab-native build or physical testing. The browser station was exercised in Chromium 131 with network disabled at desktop and mobile widths.

## Reproduce

```sh
python -m unittest discover -s tests -v
python -m orion.witness reproduce --bundle docs/evidence/first-witness-integrity --manifest-sha256 9b3350f455f6d0ce3e937424f845214ae91bc3884d8536e81b54bb8c4fd91f3c
python -m orion.discrimination reproduce --bundle docs/evidence/first-discriminating-observation --manifest-sha256 5dff7e8aa87bc13770161a4f565e7656920220e2d455e59c97d9987fb979da1b
python -m orion.discrimination export --output-dir first-discriminating-reproduced
python -m orion.discrimination scenario held_boundary --hours 72 --output boundary-72.json
python -m orion.discrimination.restart demonstrate
rustc --edition 2021 -D warnings -O native/first-discriminating-observation/main.rs -o orion-discrimination-probe
python native/first-discriminating-observation/check.py --binary ./orion-discrimination-probe
```

The [manifest](evidence/first-discriminating-observation/manifest.json) pins every evidence size and SHA-256. The Observatory can load the paired trajectories, summary, all five timeline samples, alarm audit and restart evidence; it does not authenticate the data.

**Recommended next milestone: First Temporal Corroboration.** Evaluate independent timing references and genuine subhour ORION state evolution on new blinded short-relapse cases, including compromised burst clocks, evidence loss, and wider independently reviewed instrument models. Require improved critical recall without false-friendly reserve assumptions. This recommendation is not authorization.
