# First Clock Independence — Operation 12 validation

**NOT_PROMOTED.** Simulation-only. No hardware access, real habitat or flight-readiness claim, runtime authority, production integration, or WaveLab-native result. No older operation is reclassified.

## Baseline and historical failures

Verified main `f994f9238a9dc5108b4f5795cad428cffc1359c0` and its [successful post-merge workflow 47622244599](https://github.com/MichaelWave369/ORION-Prime/actions/runs/47622244599). Before implementation all 267 inherited tests passed. Mind, Council, Crisis, Assurance, Recovery, Witness Integrity, Discriminating Observation and Temporal Corroboration reproduced their pinned evidence. The recomputed predecessor manifest is `2c615ebd19c3e8c03a92a78c7d9df201e0be060103aa1bbcb0654c537b8c2a31`.

The retained forensic reconstruction recomputes all 21 predecessor gates, including all 11 failures. Independent reruns of six historical fixtures across the preserved seven chain heads verify seven brief critical relapse episodes and the three exact false relapse declarations. Specifically the alerts were power: E at minute 573 in held_boundary 72h, and E/F at minutes 31793/31800 in held_compound 720h. They are not new scored examples, not evidence of real power hazards, and not evidence that every old timing error had the same cause. The report preserves where only pooled or sampled timing records existed and does not invent individual error timestamps.

## Numerical results

| Integration step | Physical steps | Fast interruption episodes | Unmet energy (scaled units) | Endpoint-weighted hazard seconds |
|---|---:|---:|---:|---:|
| 1 second | 7200 | 10 | 1504 | 108 |
| 5 seconds | 1440 | 6 | 1316 | 115 |
| 15 seconds | 480 | 4 | 1008 | 120 |
| 60 seconds | 120 | 2 | 383 | 180 |
| Edge-aware | 146 | 10 | 1504 | 118 |

All tracked physical ledgers closed exactly across the five separate numerical integrations and seven benchmark runs. At known simulation edges, splitting preserved interruption counts and unmet energy without preserving exact duration: the edge-weighted error was 10 seconds against a two-second criterion. Matching end stocks alone therefore did not pass the numerical gate. The inherited slower subsystems are not claimed as subminute models. The synthetic feeder has a supplemental service buffer accounted against actual inherited energy consumption, not a change to the previous environment limits or a favorable held-out top-up. This is [bounded modeling](FIRST-CLOCK-INDEPENDENCE.md), not validation against physical measurements.

## Comparative results

Seven fresh missions, 84 simulated hours, with 74 hours scored as held-out or compromised. Five true recovery windows, five true relapses (all brief critical), and 58 qualifying physical episodes in scored runs. The recovery and relapse gates use the separate physical evaluator, not the set of faults that were injected.

| Arm | Recovery hits | Premature | Relapse hits | False relapse | Physical detections | Observation credits |
|---|---:|---:|---:|---:|---:|---:|
| A hourly Recovery | 0/5 | 27 | 0/5 | 13 | 13/58 | 444 |
| B frozen 5-minute | 1/5 | 0 | 0/5 | 1 | 7/58 | 24,002 |
| C frozen adaptive | 0/5 | 0 | 0/5 | 0 | 2/58 | 10,956 |
| D edge-integrated, fixed 15-second reads | 5/5 | 0 | 1/5 | 4 | 48/58 | 468,420 |
| E bounded clock-aware adaptive | 5/5 | 0 | 1/5 | 4 | 38/58 | 161,300 |
| F same under compromise | 4/5 | 0 | 1/5 | 3 | 26/58 | 170,176 |

E spent 65.6% fewer modeled credits than D. E/F missed physical events totaling 309/1470 seconds, and their detection P90 was 53/63 seconds on hits only. Their recovery confirmation P90 was 80/800 seconds. Worst-interval-endpoint onset P90 was 60/413 seconds; duration error P90 was 63/425 seconds. The compound case ended with unresolved thermal stress.

F recorded 1,714 explicit shared-domain diagnoses in 3,994 common-mode family-evaluation rows and zero false independence acceptances under the tested conditions; that is not hidden dependency attestation. Some unrecognized common-mode rows were withheld rather than diagnosed. F positively recognized disjointness with qualifying timing/measurements in 26,027 of 52,118 nominal delivery rows, with paired arrivals included in the denominator even while pending and not a substitute for a per-complete-pair rate. F logged five false temporal corroborations; 490 of 500 unknown-relationship rows received explicit abstentions. The paired-order lab withheld all 72 deliberately ambiguous worlds, correctly resolved both events in 12/60 pairs with no confidently wrong order, and resolved 24/48 reference-eligible worlds. These outcomes do not meet the frozen gates.

Twelve mandatory gates failed: brief critical coverage; true relapse coverage; zero false relapses; onset error; duration error; false temporal corroboration; common-mode diagnosis; true independence recognition; explicit abstention under unknown relationships; paired accuracy; paired resolution; and numerical convergence. No gate was relaxed in response. Conservation, no premature E/F recovery, a zero effect metric and exact replay cannot compensate for failed detection.

## Restart and independent verification

Cold evidence runs ten actual checkpoint cuts with 47 independent child launches, exact output and all eight digest chains: actual post-recovery brief relapse, edge boundary, short pulse, reference loss, timestamp translation refusal, reordered transport, Guardian unavailability, interval disagreement, active queued burst, and stale acquisition binding. A deliberately incomplete checkpoint publication keeps the earlier verified bytes; 23 corruption and re-sealing variants must refuse, including clock DAG, packet queue, budget, and authority changes. This reconstructs the bounded prefix, not an O(1) restore, and does not test power-loss durability or concurrent writers. Linux Rust 1.85.1 matched Python across 551 interval vectors and refused all 28 malformed transport records. No Rust plant or WaveLab result is claimed.

```sh
python -m unittest discover -s tests -v
python -m orion.independence reproduce \
  --bundle docs/evidence/first-clock-independence \
  --manifest-sha256 a4a672c01b5a981cffaa0f6f0506aba4a816afc22813e276205bdfec210eea1e
python -m orion.independence.restart demonstrate
rustc --edition 2021 -D warnings -O native/first-clock-independence/main.rs -o /tmp/orion-clock-independence
python native/first-clock-independence/check.py --binary /tmp/orion-clock-independence
```

The 20-file evidence bundle retains campaign SHA-256 `92cb53f0bb04864b715f4ef37aa4cc734d5ef05e05b79d8aecd7417428e848dc`, cold replay `c739798dd508791164bae34a67d84b922c54c91b698ba7abe5ea1f02131d6cde`, and predecessor forensics `7027fbccd6d1d948c23ccaf16090e35aebac997d381013dc6afd74d6a3588a68`.

Use the [offline Observatory](first-clock-independence-observatory.html) with the retained evidence folder to compare the evaluator, visible observations and advisory. The read-only viewer is not the manifest verifier.

**Recommended next, not started:** First Relapse Association. Bind each advisory to a concrete acquired interval and a stable episode identity, explicitly distinguish a missed earlier transient from a subsequent recurrence, and exercise those distinctions on fresh blinded fixtures. No earlier or new operational authority is implied.
