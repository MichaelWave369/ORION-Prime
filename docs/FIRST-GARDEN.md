# Operation First Garden | OP-003 v0.1

**Experimental, simulation only.** First Garden is a third, additive simulator.
First Vessel and First Breath remain independent references, with their code,
tests, CLI and evidence schemas unchanged. No model calls a device, external
service, laboratory process or physical controller. All parameters and
violation thresholds are synthetic. None is a habitat design requirement.

## Compartments and hourly order

A run starts with the same state digest in all three modes. The First Breath
reference includes two gas/heat zones, power, potable and waste water, and
1,500 mol glucose-equivalent food. Garden assigns 300 of that food to an
independent emergency reserve and 25 mol of the original potable water to root
water. All profiles get identical starting crop, seed, detritus and nutrients;
they are dormant in stored mode. Equal inventories do not mean equal controls.

1. The Ecologist observes a snapshot and evaluates lamp levels 0, 0.5 and 1
   within a synthetic 16 h/day light schedule. It ranks candidates on downside
   edible production minus modeled energy cost and proposes a bounded harvest
   when the regular food inventory will not meet demand. Its one-hour growth,
   biomass and nutrient intervals are illustrative scenarios, not calibrated
   confidence bounds. It flags nutrient and generation limits, low biomass,
   decomposer imbalance and competition for electricity. The model retains the
   realized outcome beside, not in place of, the forecast.
2. The independent admission function checks issuer, tick, mode, exact world
   digest, finite numerical bounds and simulated manual hold. Refusal uses no
   lamp or harvest commands; background biology and the mechanical plant still
   advance. Admission is not cryptographic identity, an authenticated grant,
   duplicate-use enforcement or authorization outside the simulator.
3. In a growing mode, crop or edible loss transfers to detritus. Failed stock
   may reseed from a finite reserve. Potable water supplies the root reservoir;
   transpiration moves water to service-zone gas; a bounded condensate stream
   moves to the existing wastewater system. Plant maintenance and abstract
   decomposition consume O₂ and glucose-equivalent stock and release CO₂ and
   water. A scalar decomposer activity state relaxes toward a scenario target.
   There are no organism identities, sequences, growth protocols or physical
   contamination control. Contamination is only a stock-loss and efficiency
   multiplier.
4. Light uses battery energy above the allocation floor. Water, CO₂, biomass,
   available nitrogen/phosphorus and synthetic thermal response bound net
   photosynthesis. Its reaction is the inverse of nominal glucose oxidation:
   6 CO₂ + 6 H₂O → glucose-equivalent biomass + 6 O₂. The partition is 79%
   edible, 8% standing, 13% detritus, with excess mature stock explicitly
   senesced to detritus. N/P are separate conserved nutrient tracers bound in
   the nonfood organic stream and recovered as detritus is oxidized. They do
   not model dietary protein, nutrient chemistry, pH or species dynamics.
   Lighting charges an explicit electricity cost and adds 1,800 kJ/kWh as
   modeled sensible heat to the service zone. Heat pathways not represented
   include chemical energy, latent heat and the remaining lamp energy.
5. Harvest transfers edible stock to First Breath's regular food reservoir.
   The independent reserve fills immediate demand only. The unmodified
   First Breath plant advances respiration, zone exchange, water recovery,
   electricity and thermal control. Stored and hybrid modes also enable
   capture, electrolysis and CO₂ reduction; bioregenerative mode disables
   those three processes, not mixers, water recovery or thermal control.
   All three modes use the new comparison policy, not First Breath's
   historical optimizer. In stored/hybrid, synthetic feedback requests
   chemical correction only within First Breath limits. Lamp loads can
   still crowd out cooling, electrolysis or water handling.

## Ledger and evidence

- C/H/O/N include First Breath's gas and chemical pools plus measured modeled
  stocks; P is the sum of available and bound tracers. No living mass is added
  from outside after initialization.
- Free water and modeled organic substrate are **not separately conserved**
  by chemical reactions. The water ledger subtracts the accumulated net
  stoichiometric change from crew/plant respiration, decomposition,
  photosynthesis, electrolysis and reduction. The organic ledger tracks
  glucose-equivalent inventory less the corresponding changes; methane is in
  the elemental ledger, not the glucose-equivalent balance.
- Electricity is remaining battery + consumed − admitted generation; sensible
  heat is compartment heat + rejected − modeled input. These are separate
  accounts, not full first-law thermodynamic closure.
- Fractions are bounded by stock, power and action limits. Tiny floating-point
  corrections are limited to numerical boundaries; no residual is forced to
  zero in the evidence. Units are moles (including moles of atoms for elements),
  kWh, kJ, kPa and K. Comparing different residual units as a single quality
  score would be misleading.
- Rows contain the proposal, gate result, effective action, injected fault,
  forecast, realized flows, state digest, indicators, violations and residuals.
  The versioned report commits each row to the previous row by SHA-256.
  Verification reconstructs the complete pinned-model report. Re-sealing a
  modified row chain cannot reproduce the same model outputs. Hashes are not
  signatures; this cannot authenticate an experimenter or guarantee physical
  fidelity. The reference verifier does not guarantee byte equality across
  arbitrary Python/compiler/platform versions.
- Faults activate at zero-based tick 20 and release at tick 44. Apparent CO₂
  sensor drift only reaches the adviser, not the real modeled inventory.
  Growth resumption means a single observed tick at or above 1 mol after the
  fault interval; it is not recovery of the whole habitat and can occur in
  an experiment that still has violations. Per-run results retain negative
  observations.

## Run it

```sh
python -m orion.garden simulate --mode hybrid --scenario combined --hours 72 --output garden.json
python -m orion.garden verify garden.json
python -m orion.garden campaign --full --output campaign.json
```

Output files must not exist. Open `docs/first-garden-observatory.html` locally
and select a full `simulate` report to explore the timeline; the viewer does
not verify report integrity. There are no external services. Repeatable
numerical outcomes and faults are listed in [validation](FIRST-GARDEN-VALIDATION.md).

## Integration boundaries (proposed only)

| Interface | Candidate contract and next proof |
|---|---|
| PhiBot Model Foundry | Versioned Ecologist forecast inputs and typed advisory output; compare a pinned model on held-out scenarios without execution authority. |
| PhiMemory9 / PhiGenesis | Evidence digest and provenance index / checkpoint and replay lifecycle; no state writes to either. |
| Vibe | Bind scope, snapshot, proposed action and refusal evidence before considering a signed grant; not integrated. |
| PhiVital369 | Read-only simulation and process diagnostic events; not crew health or recovery permission. |
| PhiMatrix / PhiGPU | Optional synthetic resource input timelines / accelerated forecast batches; require unit checks and CPU parity. |
| PhiOS / PhiKernel | Process isolation test environment only; no timing, flight or hardware claims. |

WaveLab reports rustc/Cargo 1.100.0 on stable x86_64-pc-windows-msvc; linker/SDK
availability was not checked. No Rust simulation was used here. Keep the
validated Python reference, define shared unit/rounding and per-step transfer
fixtures, and prove differential conservation and fault behavior before
promoting a native kernel. A Rust rewrite would not fix model uncertainty.

## Remaining research gaps

No empirical calibration, species variability, gas dynamics beyond First
Breath's mixing abstraction, microbial ecology, contaminant transport, crop
nutritional adequacy, spare parts, aging, human factors or hazard analysis.
A finite successful segment does not prove sustainable operation, and this
campaign does not even pass all of its own synthetic mission constraints.
Do not use for occupied environments, real life support or spacecraft control.
