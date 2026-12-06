# Operation 11 — First Temporal Corroboration validation

**Disposition: NOT_PROMOTED.** Synthetic comparative research only. No operational or current execution authority, no real-time or WaveLab validation, no integration with sibling projects. This record does not change any earlier disposition.

## Verified baseline and reproducibility

Main and experiment parent: `22740c8a4ef734718726429afd1ba9cb7b61d542`. The pinned post-merge workflow [47611656896](https://github.com/MichaelWave369/ORION-Prime/actions/runs/47611656896) succeeded. Before editing, all **241 inherited tests** passed. Mind, Council, Crisis, Assurance, Recovery, Witness Integrity and Discriminating Observation reproduced their pinned evidence. The independently recomputed predecessor manifest was `5dff7e8aa87bc13770161a4f565e7656920220e2d455e59c97d9987fb979da1b`. No historical evidence, code, limits or learned weights were replaced.

```sh
python -m unittest discover -s tests -v
python -m orion.temporal reproduce \
  --bundle docs/evidence/first-temporal-corroboration \
  --manifest-sha256 2c615ebd19c3e8c03a92a78c7d9df201e0be060103aa1bbcb0654c537b8c2a31
python -m orion.temporal.restart demonstrate
rustc --edition 2021 -D warnings -O native/first-temporal-corroboration/main.rs -o /tmp/orion-temporal-probe
python native/first-temporal-corroboration/check.py --binary /tmp/orion-temporal-probe
```

Twenty-four retained JSON files, including the externally pinned manifest, cover scores, frozen configuration, resolution comparisons, silent read-only observation, alarm transitions, the order-ambiguity lab, and cold-process evidence. Sample timeline shards are exact projections, not a substitute for all regenerated ticks. Select the bundle folder or its files in the offline [Temporal Corroboration station](first-temporal-corroboration-observatory.html); evaluator truth and clock-local observations are separately labeled. The viewer is not the manifest verifier.
Offline Chromium 131 smoke testing loaded all 23 data files at 1280- and 360-pixel widths, rejected four malformed/conflicting inputs, and made no external requests.

| Witness | SHA-256 |
|---|---|
| Campaign | `534116faf55957e4ac7c7c69dc641c9b031f66608362b225c34599632abcf171` |
| Raw alarms | `749aab4d03e2fb43193dd1e4a1feb0f1e788b66faeb67f3a57bcf46f12b712dd` |
| Order-ambiguity pairs | `64439c57691464b8898eb8c9ed50425b76fd6d4646ef9fcb6a6034e514aed215` |
| Cold replay | `cf4a98823404260ae15ade3be624b5e694c7526e483664255fa73beaa0952c85` |

Six checkpoint cuts resumed with byte equality and agreement on all seven chains (physical, alarms, packets, clock lineage, advisory, budget, independent scoring truth). The 37 launches exercised actual new processes: queued delay between hour-aligned ticks, active burst, in-progress brief power relapse, clock disagreement, unavailable synchronization and unresolved conflicting references. Interruption left the verified prior checkpoint intact. All 20 refusal cases passed, including re-sealed queue/timestamp/budget/counter/authority/chain changes. Reconstructing the bounded prefix is not an O(1) restore and does not prove crash-consistent power-loss or concurrent-writer operation. Rust 1.85.1 Linux and Python matched on 829 timing interval cases (20 fresh, 244 hold, 565 refused) and 25 malformed vectors. Rust parity checks the bounded clock primitive, not the plant, scheduler, runtime or WaveLab.

## Numerical findings

Separate 1-, 5-, 15-, 60-minute and state-adaptive integrations at 72, 369 and 720 hours had **exact zero** C/H/O/N, nutrient, reaction-adjusted water, electricity, sensible-heat and contamination-tracer residuals. Explicit integer transfer closure is not a validation against real physics. The 1-minute model retains the two-minute power cutoff; it disappears in all four alternatives, at every tested horizon. At 72 hours the adaptive run used 3,187 physical steps vs 4,320 at one minute. The five-minute solver's final water differed by 46,492 stock units (~0.775 mol) and its thermal peak hazard-score differed by 5, yet it missed the cutoff and therefore failed convergence for this transient purpose. Adaptive integration is not evidence of a safe downsampling rate. The fixed-point stock model uses the legacy Breath initial resource envelope (100 kWh, capacity 120, 20,000 mol total liquid water including root water, 1,500 mol food) without a special held-out top-up. Its coupled approximations and reserve witness definition are not numerical equivalence to the original Gardening/Recovery plant. At 720 hours atmospheric, water and ecosystem hazards remain unresolved in the compound case.

## Comparative results, same one-minute physical trajectories

Nine missions, 1,890 simulated hours total, including 1,746 scored held-out/challenged hours, 65 qualifying physical episodes, 26 recovery windows, 17 relapses and seven brief critical relapses. No nominal anchor is pooled into held-out results. Scoring counts complete event windows, not injected disturbances, repeated reports or a collection of per-minute positive labels.

| Arm | Verified recovery | Premature | Recovery P90 (min) | Relapses | Brief critical | False relapse | Credits |
|---|---:|---:|---:|---:|---:|---:|---:|
| A frozen Recovery hourly | 6/26 | 16 | 900 | 9/17 | 0/7 | 0 | 10,476 |
| B frozen Witness Integrity hourly | 11/26 | 7 | 960 | 9/17 | 0/7 | 0 | 10,476 |
| C frozen primary-only Discrimination hourly | 0/26 | 0 | — | 0/17 | 0/7 | 0 | 10,476 |
| D fixed five-minute | 24/26 | 1 | 767 | 13/17 | 4/7 | 3 | 565,704 |
| E capped event-triggered | 22/26 | 0 | 1,117 | 12/17 | 4/7 | 2 | 276,770 |
| F capped, challenged | 20/26 | 0 | 2,168 | 11/17 | 3/7 | 1 | 278,785 |

E used 51.1% fewer modeled credits than D without exceeding the 2,200-per-epoch hard cap. It did not improve brief critical coverage over D. E detection/onset/duration errors or delays at P90 were 24/125/611 minutes (only matches with measurable timing; see counts in JSON). F left all 14,379 uncertain family assessment rows without a positive claim, but it still falsely accepted independence in 15 of 259 common-mode evaluation rows. Zero were specifically diagnosed as shared clocks; other refusals may reflect symptoms rather than diagnosis. The finite paired-order lab correctly resolved both worlds in 12 of 48 pairs, with 24 of 48 reference-available worlds resolved and zero confidently incorrect orderings. These are insufficient under both frozen paired coverage gates. The model retained 56,485 raw physical minutes with an alarm across all nine runs, separate from advisory success or failure. A/B/C's costs price their modeled hourly acquisition; their methods share the same hourly view, so independent sets of instruments are not inferred.

Old recovery, latency, relapse, false-assertion, false-independence, effects and paired gates remain in force. The joint E/F candidate fails 11 gates: brief critical coverage, detection latency, onset error, duration error, false physical relapse, recovery latency, false independence, common-mode diagnosis, paired accuracy, paired resolution, and numerical convergence. No later stage is authorized.

**Recommended next, not started:** First Clock Independence. Use distinct measurement physics, unpredictable run-scoped acquisition challenges where modeling justifies them, genuinely separate clock and transport fault domains, and a fresh blinded test set. Compare explicit edge-aware short integration with fixed-minute reference and retain all 11 failures as regressions rather than modifying this held-out record.
