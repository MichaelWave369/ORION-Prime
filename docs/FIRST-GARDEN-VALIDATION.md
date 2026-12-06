# First Garden validation | OP-003-E01

## Baseline and run

- Pinned baseline: `f0544c79c5bd8448295ebdd53a0df4102809aec0` (merged PR #2).
  Reproduced 75 inherited tests and both 10-scenario campaigns on Linux/Python
  3.12.16. First Breath's 369-hour nominal and 72-hour compound chain heads
  matched the historical validation document, respectively
  `229e370c100332051e2e80887fe48662e8f61907c58bac1e6f3035b534794979` and
  `248fc7332fd104d366b80402639f5ddd958f7728b900c5d8200ee5f462e2920e`.
- 15 First Garden tests added; **90 total** locally. Includes 369-hour
  conservation across three modes, exact baseline transition comparison,
  bounded transfers, faults, re-sealing refusal, repeatability, CLI
  no-overwrite and manual holds. The repository's unchanged CI discovers them
  across Windows, Linux and macOS on Python 3.12 and 3.13.
- **39 experiments / 38,259 modeled hours**: 15 matched nominal runs and
  24 × 72-hour disturbance runs across the two growing modes. All 39 match
  one initial state digest. These are independent runs, not one continuous
  38,259-hour mission. No failure rows were removed.
- [Full machine-readable summary](evidence/first-garden-campaign-v1.json)
  includes all chain heads, flags, atmospheric ranges, power/water totals and
  recovery timestamps. Campaign summary has no hourly rows; regenerate them
  via `simulate` and compare heads. Summary file SHA-256:
  `5404ec2a801dbb58b05d0adc5339e967ae80ac47ea2966bfcea12c7a70b72279`.

## Matched nominal trials

“First unmet” is the zero-based tick with unmet metabolic demand
(glucose substrate **or** oxygen shortage), not always an empty pantry.
“Breach” is any of the synthetic indicators, including cumulative demand,
so a breach may persist after partial recovery. Food and unmet demand are
mol glucose-equivalent. Garden kWh excludes mechanical systems.

| Steps (h) | Mode | Breach ticks | First unmet tick | Unmet | Harvest | Garden kWh |
|---:|---|---:|---:|---:|---:|---:|
| 72 | Stored | 0 | — | 0.00 | 0.00 | 0.00 |
| 72 | Bio | 56 | — | 0.00 | 0.00 | 80.00 |
| 72 | Hybrid | 0 | — | 0.00 | 0.00 | 80.00 |
| 369 | Stored | 182 | 187 | 1,452.00 | 0.00 | 0.00 |
| 369 | Bio | 353 | 230 | 888.85 | 632.59 | 422.40 |
| 369 | Hybrid | 219 | 210 | 1,089.47 | 362.53 | 256.45 |
| 720 | Stored | 533 | 187 | 4,260.00 | 0.00 | 0.00 |
| 720 | Bio | 704 | 230 | 3,149.37 | 1,182.25 | 814.40 |
| 720 | Hybrid | 570 | 210 | 3,498.88 | 761.12 | 626.05 |
| 2,160 | Stored | 1,973 | 187 | 15,780.00 | 0.00 | 0.00 |
| 2,160 | Bio | 2,144 | 230 | 12,395.98 | 3,455.63 | 2,446.40 |
| 2,160 | Hybrid | 2,010 | 210 | 13,653.09 | 2,126.91 | 2,162.05 |
| 8,856 | Stored | 8,669 | 187 | 69,348.00 | 0.00 | 0.00 |
| 8,856 | Bio | 8,840 | 230 | 55,371.58 | 14,048.03 | 10,035.20 |
| 8,856 | Hybrid | 8,706 | 210 | 61,646.22 | 7,701.78 | 9,304.45 |

The hybrid delayed its first missed metabolic demand by 23 ticks relative to
stored (210 vs 187) while drawing 256.45 garden kWh in the 369-hour run.
Stored spent 4,634.04 kWh total, bio 3,485.55, and hybrid 5,205.15. Bio missed
its first metabolic demand at tick 230, but hit atmospheric flags from tick
16; 369-hour habitat O₂ fell to 0 kPa in the model. Hybrid was numerically
better than bio on 369-hour atmosphere (habitat O₂ 20.75–25.51 kPa, CO₂
0.10–1.00 kPa), not on unmet metabolic demand. It hit its first synthetic
breach at tick 150. Hybrid and bio reduced, but did not eliminate, cumulative
unmet demand at every horizon after 72 hours. No long-horizon configuration
met the simulated constraints. These absolute values are not physical safety
targets.

Hybrid combined fault produced 45 breach ticks and no post-fault growth tick
above the recovery marker by hour 72. Bio combined fault resumed measurable
growth at tick 48 but had 56 breach ticks; growth resumption was not
whole-system success. Hybrid circulation, nutrient availability and power
fault runs also did not cross the marker after release within the window.
The sensor-drift cases retain biased observations in advisory evidence even
where the discrete action and trajectory are unchanged. Both manual-hold
runs denied 24 proposals; no admitted harvest or lighting during that
interval. All captures and failures remain in the reference outputs.

## Maximum absolute residual across all 39 experiments

| Account | Max residual (account's units) |
|---|---:|
| carbon_mol | 3.356e-09 |
| electrical_kwh | 5.282e-09 |
| hydrogen_mol | 3.525e-08 |
| nitrogen_mol | 1.455e-11 |
| organic_net_glucose_mol | 2.074e-10 |
| oxygen_mol | 2.381e-08 |
| phosphorus_mol | 7.105e-14 |
| sensible_heat_kj | 2.861e-06 |
| water_net_mol | 1.310e-08 |

These are numerical balance checks. They do not establish correct physics,
physiological relevance or life-support safety. See model assumptions and
unmodeled pathways in [First Garden](FIRST-GARDEN.md).

## Reproduce and inspect

```sh
python -m unittest discover -s tests -v
python -m orion campaign
python -m orion.breath campaign
python -m orion.garden campaign --full --output reproduced-campaign.json
python -m orion.garden simulate --mode hybrid --scenario combined --hours 72 --output garden.json
python -m orion.garden verify garden.json
```

The two local full campaigns were generated from the same code. Their exact
file equality is checked separately from reference replay. The offline
observatory was exercised with an actual 369-hour report in Chromium 131
headless, with browser networking disabled: timeline changed, no request
or page error was observed; 8,856 rows were accepted, 8,857 refused, and
markup-shaped fixture content rendered as text. Browser behavior is not
cross-platform qualified. Repository CI tests simulation and replay, not
browser/hardware integration.

**Recommendation:** First Mind should predict recovery and shortfalls before
they occur, with held-out faults, an untrained baseline, explicit uncertainty
and no execution authority. Separately characterize the observed lamp,
chemical and cooling energy contention before changing model coefficients.
