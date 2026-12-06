# Operation First Breath — OP-002 v0.2 (experimental)

Status: executable simulation layer, not calibrated. First Vessel remains the independent regression reference; no existing scenario or test has been rewritten. First Breath introduces a versioned evidence schema and does not silently reinterpret earlier reports.

## Capability contract

| Concern | First Vessel | First Breath |
|---|---|---|
| Atmosphere | one synthetic inventory | two fixed-volume ideal-gas compartments, individual partial pressures |
| Chemistry | separate resource pools | explicit balanced reactions and C/H/O/N atom accounting |
| Water | recovery abstraction | chemically generated/consumed water, potable, wastewater, reject |
| Heat | not modeled | two lumped sensible-heat inventories, conservative exchange, external heat sources/sink |
| Power | power budget | bounded electricity supply and demand, explicit unmet base load |
| Executive | four controls | six typed controls, multi-scenario lexicographic lookahead |
| Authority | tick and issuer string | additionally bound to exact state digest; rejects stale snapshots |
| Evidence | first-vessel rows | versioned flow extents, partial pressures, descriptive uncertainty, discrepancies, exact replay |

## Model and units

The notional habitat and service zone are separate, well-mixed gas volumes in m³. Gas and reservoir quantities are mol; temperature is K, pressure kPa, electrical energy kWh, sensible heat kJ. A one-hour step is a modeling interval, not a flight controller deadline. All workloads, geometry, capacities, efficiencies, costs and thresholds are synthetic. Glucose is a representative organic substrate, not a dietary plan.

For each gas i: partial pressure = n_i R T / V / 1000, using R in J/(mol K). Total pressure is the sum of gas partial pressures. Moisture is an existing water-vapor inventory; evaporation, condensation and humidity control are not modeled. Gas exchange moves a fraction of the amount required for equal molar concentration, not a pressure-driven flow solution. The leak fault transfers a fraction of habitat gas into an external accounting reservoir that cannot be reclaimed. It is not an orifice model.

Reaction extents are limited by available reactants and (for modeled electrical equipment) available electricity. The balanced model reactions are:

- Respiration abstraction: C6H12O6 + 6 O2 → 6 CO2 + 6 H2O.
- Electrolysis: H2O → H2 + 0.5 O2.
- CO2 reduction (Sabatier): CO2 + 4 H2 → CH4 + 2 H2O.
- CO2 capture simply transfers gas into the captured inventory.
- Water handling transfers drinking/metabolic water into wastewater; 98% of processed water transfers to potable inventory, remaining 2% transfers to a reject store. This is a fixed scenario assumption, not a water-quality or guaranteed recovery claim.

All reaction products are stored explicitly. Methane and hydrogen stores are accounting pools, not physical storage designs; fire, toxicity, storage limits, containment, pressure hardware, contaminants and biological processes remain unmodeled. There is no claim of a chemically complete habitat.

The atom-count matrix maps every modeled species to C/H/O/N. Summing all pools including external losses preserves each element. The electricity ledger uses battery + consumed - admitted generation. The sensible-heat ledger uses sum of compartment heat + rejected - external heat input. Heat transfer is a bounded fraction of the two-zone equilibrium heat exchange. Electricity and sensible heat are **separate accounting ledgers**, not full thermodynamic conservation: reaction enthalpies, leak enthalpy, changing heat capacity, humidity latent heat, equipment efficiency and electrical waste heat coupling are not modeled. The current electrical costs are invented model coefficients.

## Intelligence and authority

The controller considers 12 fixed action combinations for three successive ticks under three hypothetical fault environments (nominal, partial gas-process degradation, partial power/thermal degradation). The objective is lexicographic: number of synthetic target violations first, resource/comfort-like penalty second. It is a small robust lookahead baseline, not trained intelligence or an optimality proof. Fault injection is independent of the hypothesized disturbances. The precise synthetic state is observed by this simulator, not inferred from hardware telemetry.

An intent identifies issuer, tick, exact state hash and typed action. The gate refuses mismatched snapshots, stale ticks, wrong issuer, non-finite and out-of-range values, and manual hold. No cryptographic identity, real process isolation, physical actuator interface or durable single-use grant is present; duplicate admission at the same unadvanced snapshot is not prohibited by this pure function. The mission runner serializes exactly one step per tick. A simulated executive outage invokes a predefined toy fallback. This fallback has no real safety guarantee.

Flow discrepancies compare nominal expected vs actual simulated flow extents including leakage and mixing. They are oracle-level diagnostic fixtures, not independent sensor fault isolation. Pressure, partial pressure and temperature intervals are illustrative bounded readings around exact model values; they are not empirically calibrated confidence intervals or used as guardrail guarantees. Future work must replace this perfect-state assumption with independent observations and validated uncertainty propagation.

## Verification and limits

Run:

```sh
python -m unittest discover -s tests -v
python -m orion.breath campaign
python -m orion.breath simulate --scenario compound --hours 72 --output breath.json
python -m orion.breath verify breath.json
```

Every run logs state hash, action admission, fault, realized flow extents, indicators, uncertainty display, discrepancies, violations and conservation residuals. Reports are hash-chained and replayed in full. All numerical ledgers remain visible even when experimental limits are breached. A valid hash is not a signature or externally validated evidence.

Acceptance here is limited to software accounting, numerical fixtures, gate refusal, scenario execution and replay. Calibration against independent experimental data, physically valid pressure/flow/thermal models, multi-sensor uncertainty, hazard analysis and an independent safety controller remain open. No physical use, closed chamber occupancy, real life support, flight hardware or chemical system is authorized. NASA ECLSS architecture and the ESA MELiSSA work motivating this design are referenced in [the research trade study](RESEARCH.md).
