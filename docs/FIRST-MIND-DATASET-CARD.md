# Dataset card | First Mind Synthetic Missions 1.0.0

**Intended use:** Repeatable ecosystem-forecast benchmarking against the pinned
First Garden numerical simulator. No real measurements, people, organisms,
training downloads, personal data or external model APIs.

- Source revision: `ddf8f4fdc9dc8abcb882e975ce802cabcc4d30eb`.
- 50 complete synthetic missions, 33,120 modeled hours; 1,400 windows including
  36 with intentionally missing telemetry. 20 train, 9 validation, 21 test missions.
- Each mission is assigned to a single partition and named fault family before
  sampling. Seeds, mode, exact fault window, inventory multipliers, and
  initial/final states' hashes are retained in the
  [dataset manifest](evidence/first-mind/dataset-manifest.json).
- The 9 validation missions split into 6 model-selection and 3 calibration
  missions, with every validation family represented in both groups. Training
  coefficients use only train rows; test never enters fit, calibration or
  model selection. The test set is now consumed for this version's promotion
  decision. Do not tune on it and call it fresh again.
- Forecast anchors: 24, 78, 120, 162, 237, 348, 480 h. Windows are 6, 24, 72,
  168 h ahead, over post-step observations. Two trajectories run 1,008 h
  for provenance, but no forecast begins after 480 h.
- The 47 features are current synthetic stocks and observables, 6 h/24 h
  historical first differences per hour, 6 h harvest rate, periodic clock
  sine/cosine and one-hot mode. No scenario IDs, seeds, schedule flags, future
  faults or absolute mission clock in the observation. Future labels are not
  used to reconstruct the observation. JSON rows are generated on demand,
  not required to score the retained model.
- Held-out families cover novel reserves, drift, missing telemetry, extended
  darkness, respiration disturbance, power collapse and compound faults.
  A disjoint named family may still share a physical knob with training, such as
  short dimming vs prolonged blackout. These are not independent real habitats.

| Target | Meaning |
|---|---|
| `unmet_metabolism_eta_h` | First future hour with simulated metabolic shortfall; H+1 denotes no event observed in the window. Subsequent hourly shortfalls may appear as separate events. |
| `food_reserve_mol` | End glucose-equivalent accessible food plus edible and emergency pools; not a nutrition model. |
| `atmospheric_imbalance_fraction` | Fraction of future hours any zone fails a First Breath experimental limit. |
| `habitat_o2_kpa`, `habitat_co2_kpa` | Terminal partial pressures; proxies, not a medical or transient deprivation risk estimate. |
| `min_battery_kwh` | Minimum future battery; energy contention proxy, not full unmet-load prediction. |
| `potable_water_mol` | Terminal simulated potable pool. |
| `nutrient_buffer_growth_mol` | Minimum modeled N/P abundance in formation-equivalent moles. |
| `standing_biomass_mol`, `harvested_mol` | Terminal standing biomass and cumulative future simulated harvest. |
| `ecological_stress_fraction` | Fraction of window with bounded synthetic stress criteria; zero by definition in stored mode. |

The physics comparator gets the full current state (with observed CO₂ bias
where applicable), unlike the learned models. It never sees future faults.
Persistence holds observed levels/status and a trailing harvest rate. All
comparators abstain on missing telemetry. Missing intervals are not imputed.
Named fault severity distributions are illustrative; holdout accuracy is not
a reliability estimate outside this generator.

## Fingerprints

Dataset rows using First Mind file serialization (ASCII/sorted keys/compact
JSON, **final LF**): `fc4aec49915d719cf5bedc03e3c512ef3e11c4ba43b6fe4f213e9592ababf013`.
The manifest also retains the simulator's earlier canonical object digest
without a final LF under `row_sha256`:
`2885e986ca0a74951453637d0b9045ece31e1bf255f6de749636682a934042f7`.
These are intentional different serializations of the same row contents.
