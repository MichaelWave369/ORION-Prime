# First Assurance validation

**Disposition: NOT_PROMOTED. Simulation only; no current authorization.**

The exact inherited base is `ad29256c00668f52d72917869594c310e704e0e0` (merged PR #6). All 146 inherited tests passed before implementation, and the First Crisis bundle replayed exactly against its independently pinned manifest `e67d589d87c7bb34e05699d40d5d58ed551af13c75f98792d7d73210a5c4c611`. Its prior six post-merge CI check conclusions were successful. None of the earlier dispositions, safety limits, model weights or evidence files were changed.

## Held-out experiment

20 runs, 6,408 modeled hours overall, 11 held-out runs and 141 held-out direct family episodes. 72 and 369 hours for every case; 720 hours for the nominal control and three compound/interleaved/cascade cases. Development and held-out combinations differ; the pre-scoring schedules, thresholds and comparison rules are in [design.py](../orion/assurance/design.py), Git blob `f9b4d99f2d95bed71f99dd2a0b14588dacad27a6`. No tuning was performed on the held-out results. The common packet, physical path and raw audit each have independent deterministic chains.

| Method | Episodes found / 141 | Active fault family-ticks found / 1,107 | Mean first-hit delay, h | Out-of-window family-ticks | Repeat in-window flags | Operator-view flags | Critical onset misses |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: thresholds | 35 | 238 | 2.143 | 3,807 | 203 | 4,045 | 74 |
| B: Council rules | 82 | 590 | 0.280 | 3,927 | 508 | 4,517 | 54 |
| C: watchdog | 112 | 752 | 0.313 | 3,927 | 640 | 4,679 | 24 |
| D: causal | 141 | 952 | 0.291 | 0 | 0 | 135 | 0 |

The delay means are on different detected subsets. A/B/C operator-view numbers count every legacy emitted family flag, not actual notifications delivered to a person. Active detection and a new incident notification are distinct: 135 of D's alerts matched a distinct new or recurrent episode and 141 episodes had at least one active assessment; D still missed 155 positive ticks. Critical onset was scored on same-family observation within two hours of the onset. Legacy flags outside fault windows may be valid symptoms: none of the original raw flags were removed or silenced.

D identified 3,903 of 4,151 residual-damage family-ticks (94.0% recall) with 1,327 false positives and 248 misses. It identified 427 of 4,763 cascading family-ticks. The 10,500 correct symptom family-ticks, 55 false and 769 missed are a separate symptom task. Family-attribution precision refers only to same-family direct markers in this synthetic model, not causal diagnosis of real equipment. Of 11,032 abstention family-ticks, 145 coincided with a direct fault. D made **75 premature direct-incident recovery claims**, correctly closed only seven of 77 separate simulated recovery opportunities, and made 512 symptom-only closures tracked separately. No premature recovery is a hard gate. All approaches share 4,771 inherited boundary-violation ticks across the campaign; none improved the plant or changed authority. The independent monitor logged 3,460 stop, 9 abort, 103 hold and 2,836 observe labels; none caused an effect.

The simulated direct marker is constructed from a latent equipment-response proxy, plus lag, crosstalk, periodic noise and masking. It is deliberately informative and is the likely driver of the very high direct scores. It is not independently calibrated or a guarantee about unavailable, misleading, correlated or adversarial real sensors. A/B/C use their original projections of the identical packet; the experiment does not hold their feature use constant with D. Persistent burden is parallel, not a new quantitative calibration, and generic coefficients cannot distinguish actual thermal/chemical/biological effects.

## Independent process experiment

The retained synthetic journal uses 14 distinct child launches. The interrupted writer exited after staging partial bytes, before rename, and the previous pinned journal remained unchanged. Two cold resumes and export/import matched the uninterrupted result. Nine damaged or invalid cases fail closed, including a re-sealed conflicting history, duplicate/out-of-order data, lost Guardian during verification, and attempts to reuse historical receipts. The second fault resets recovery, and expired/consumed authorizations are recorded but never restored. This is a bounded journal fixture, not a real Guardian outage, crash-durable power-loss test, authenticated log, multiwriter/network storage proof or proof of identical integrated plant resumption. The external pin is a comparison digest, not a signature. The report retains exact journal data and refusal witnesses. No real permission or effect exists.

## Reproduce

From this checkout with Python 3.12+:

```sh
python -m unittest discover -s tests -v
python -m orion.crisis reproduce --bundle docs/evidence/first-crisis --manifest-sha256 e67d589d87c7bb34e05699d40d5d58ed551af13c75f98792d7d73210a5c4c611
python -m orion.assurance reproduce --bundle docs/evidence/first-assurance --manifest-sha256 218f1f6c1bb81d70206a22780df32e8e1898881c0a66d127ee7c3847b1bfeda4
python -m orion.assurance export --output-dir assurance-reproduced
python -m orion.assurance scenario held_compound --hours 72 --full --output compound-72.json
python -m orion.assurance.restart demonstrate
rustc --edition 2021 -D warnings -O native/first-assurance/main.rs -o assurance-probe
python native/first-assurance/check.py --binary ./assurance-probe
```

Manifest and retained bytes are verified separately from exact re-execution. Run a scenario with `--full` for every simulated hour and the full common packet. The bundle retains exact benchmark, lossless raw alarm runs, journal/restoration evidence and one selected timeline sample. Exact byte parity was tested locally and is separately enforced by the Linux replay CI step. Native Linux Rust 1.85.1 matched 1,282 Python vectors and refused all 19 malformed vectors. No WaveLab-native build or test was conducted. Python/Rust parity covers monitor checks only, not plant physics or the full incident classifier.

| Evidence | SHA-256 |
|---|---|
| manifest.json | `218f1f6c1bb81d70206a22780df32e8e1898881c0a66d127ee7c3847b1bfeda4` |
| campaign.json | `b467b3980181fa2368422b7a774d562ea2ab7eac7d003317f60acc468c9f9ac4` |
| raw-alarms.json | `1372e002f4e6467108817b8886d0967021ef8b042f9de63a4e42c4531af6f145` |
| restart.json | `82fbc28392bc647675c18f24f8aceb8bab68938142fdec51af635c28b725f3bf` |
| timeline.json | `0f4326ee73b2ac6beebf23962a02c085a43a0ca71cbb4d36c2ca1c5f1ef84daf` |

**Recommended next milestone: First Recovery.** Add independent recovery witnesses, challenge shared-failure sensor cases and post-recovery relapse on fresh blinded scenarios, then test persistent integrated replay without loosening limits or routing authority through the correlation engine. No such phase or physical release is authorized by this result.
