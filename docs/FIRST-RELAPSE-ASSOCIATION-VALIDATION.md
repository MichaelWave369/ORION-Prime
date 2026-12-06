# First Relapse Association — Operation 13 validation

**NOT_PROMOTED.** Simulation only. No equipment access, production integration, execution authority, repository merge, or spacecraft-safety claim. Earlier decisions remain unchanged.

## Baseline and reconstruction

Pinned main: e0815f5689fe4c5f98ac7d6b9b261d0062a95877. Its [post-merge CI](https://github.com/MichaelWave369/ORION-Prime/actions/runs/47625331206) succeeded. Before editing, all 298 inherited tests passed; the First Clock Independence manifest matched a4a672c01b5a981cffaa0f6f0506aba4a816afc22813e276205bdfec210eea1e. Mind, Council, Crisis, Assurance, Recovery, Witness Integrity, Discriminating Observation, Temporal Corroboration and Clock Independence evidence reproduced at the preserved pins.

The separate forensic record reconstructs all 12 prior failed gates. Chain-checked historical replays locate all four false bounded-E alerts (power, second 26,275 in four runs) and all five genuinely brief critical recurrences (only one hit). It also records timing-P90 witnesses, unknown dependency diagnosis, false clock/temporal corroboration and failed paired-world coverage. These results are not new scoring data or proof of which cause dominated any unobservable interval.

## Duration accounting

The old edge solver's 118 affected seconds included a 13-second feeder segment. Ten of those seconds still received service from the buffer; only the final three were unmet. The independent constant-forcing stock reconstruction and the direct one-second reference matched *all* 108 affected second cells and reconciled every checked aggregate flow. This is not a retrospective replacement of the old solver or benchmark. Conservation still closes; the accounting correction does not create a sensor sample or a detection.

## Fresh held-out comparison

Seven new missions, **80 simulated hours**, of which 70 scored. There were 48 distinct physical episodes, 43 non-recurrences, five genuine recovery windows and five true recurrences (all brief critical). A and B are the frozen prior clock and temporal rules on this new plant. The record-level interval test is stricter than the detection test.

| Arm | Physical detections | Recovery hits | Premature recovery | True recurrence | False recurrence | Synthetic observation credits |
|---|---:|---:|---:|---:|---:|---:|
| A frozen Clock Independence | 23/48 | 3/5 | 0 | 0/5 | 3 | 147,567 |
| B frozen Temporal Corroboration | 2/48 | 0/5 | 0 | 0/5 | 0 | 10,071 |
| C primary association | 26/48 | 0/5 | 0 | 0/5 | 0 | 32,561 |
| D independent interval binding | 24/48 | 4/5 | 1 | 0/5 | 0 | 118,224 |
| E compromised interval binding | 25/48 | 2/5 | 0 | 0/5 | 0 | 126,877 |

The new methods reduced false recurrence relative to A, **not** true recurrence misses. D/E issued six correct new-event claims each, out of 43 non-recurrent physical episodes (13% recall after integer floor). Repeat continuation records dominate the stricter association counts (D 601/608, E 525/531). These are not calibrated probabilities. No configurable confidence threshold was changed in response. The machine report retains candidate ambiguity, fragmentation, merging, duplicate suppression, missed duration and interval errors as separate fields.

E produced 147 explicitly earlier delayed-evidence records, 104 duplicate suppressions, and 1,771 unresolved or conflicting candidate records. It had two false confidence acceptances on common-domain rows and five false temporal corroborations. E recorded 500 shared diagnoses in 510 common-mode comparison rows, not a proof of hidden-independence detection. Both D/E had duration-error P90 of 602 seconds on matched bounded cases. The paired study gave identical primary observations in all 50 pairs; both worlds were correctly associated in 10 pairs, 20/40 reference-eligible worlds resolved and all 80 intentionally ambiguous worlds withheld without a confidently wrong recategorization. These outcomes still fail the paired coverage gates.

Eleven gates failed: brief recurrence, recurrence recall, duration error, false confident episode association, false independence, false temporal corroboration, new-event recall, paired accuracy, paired resolution, recovery coverage and zero premature recovery. A refusal-only or expensive observer cannot pass.

## Independent verification

The cold harness used 51 fresh processes, matched eleven cold resumes, and refused all 25 deliberately altered cases. It compares actual boundary witnesses, not labels alone: active disruption, ambiguous association, late packet, reordering, clock refusal, provisional quiet, real recurrence, absent reference, Guardian unavailability, duplicate, and retained bound measurement. It compares complete outputs and all nine evidence chains, preserves the prior bytes through interrupted checkpoint publication and refuses edited and re-sealed packet/episode/claim/authority histories. It regenerates the bounded prefix, not a performance or concurrent-reader guarantee. The Linux Rust primitive agreed with Python on 266 interval cases and refused 20 malformed input records. No native WaveLab, hardware timing, production security or field availability is claimed.

```sh
python -m unittest discover -s tests -v
python -m orion.relapse reproduce \
  --bundle docs/evidence/first-relapse-association \
  --manifest-sha256 9fb557009398048c40efdfc599f625bb3265cff65739a23f0594c71f01d7a60a
python -m orion.relapse.restart demonstrate
rustc --edition 2021 -D warnings -O native/first-relapse-association/main.rs -o /tmp/orion-relapse-association
python native/first-relapse-association/check.py --binary /tmp/orion-relapse-association
```

The 29-file bundle retains campaign SHA-256 6803169b895120ce77e2041088e19c3c00b7c5c843ef4467e83d4d9ae7360b08, cold replay SHA-256 0b3a4a466fbb563d27502314cb4773eb19efd52dc89dcab4f14a97e2cffac93c, and independent forensic SHA-256 0c5626ae15acd4060150b082b4d5d779e741fbbb224891e8c84127a2c2d6be07.

The [read-only Observatory](first-relapse-association-observatory.html) loads the local retained evidence directory. Its display is not validation of the manifest or any asserted physical association.

**Recommended next, not started:** First Edge Witness. Test independently acquired quiet-before/hazard-after transitions, with paired missed-event controls, before attempting less conservative relapse labeling. No authority is implied.
