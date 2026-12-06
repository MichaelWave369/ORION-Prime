# Research and advanced options — OP-R01

The following references substantiate the architecture motivations. They do not endorse ORION-Prime, its parameters, or its implementation.

- NASA, [Environmental Control and Life Support Systems](https://www.nasa.gov/reference/environmental-control-and-life-support-systems-eclss/): separate air revitalization, water recovery, electrolysis and CO₂ reduction. Model each flow and consumable explicitly.
- NASA, [ISS water recovery milestone](https://www.nasa.gov/missions/station/iss-research/nasa-achieves-water-recovery-milestone-on-international-space-station/) (2023): demonstrated 98% recovery with brine processing; account for unrecovered material and operating conditions.
- ESA, [MELiSSA pilot plant](https://www.esa.int/media/life-supporting-pilot-plant) and [MELiSSA recognition](https://www.esa.int/Enabling_Support/Space_Engineering_Technology/ESA_s_MELiSSA_life-support_programme_wins_academic_recognition): compartment-based bioregenerative research, not evidence of a flight-qualified complete biological closure.
- Severinghaus et al., [Oxygen loss in Biosphere 2](https://doi.org/10.1029/94EO00285) (1994): soil respiration and concrete carbonation masked oxygen loss; model hidden sinks and independent observations.
- NASA JSC, [Simulation and modeling](https://www.nasa.gov/reference/jsc-simulation-modeling/): Trick and JEOD offer simulation and spacecraft dynamics context.
- NASA, [software engineering procedural requirements & standards](https://www.nasa.gov/intelligent-systems-division/software-management-office/nasa-software-engineering-procedural-requirements-standards-and-related-resources/): safety, assurance and independent verification are whole lifecycle responsibilities.

## Advanced technical trade study

| Capability | Candidate approaches | Recommended sequence / evaluation |
|---|---|---|
| Plant dynamics | lumped ODE/DAE; finite volume; agent-based ecology; coupled multi-rate co-simulation | conservation-first ODEs; use measured validation and stiff solvers; only deploy CFD where spatial gradients matter |
| State estimation | robust median, Kalman/EKF/UKF, particle filters, moving horizon estimation | start calibrated redundancy; compare filters on bias, delay and unobservability; retain uncertainty intervals and out-of-distribution flags |
| Fault diagnosis | balance residuals, CUSUM, analytical redundancy, Bayesian fault trees, graph models, autoencoders | isolate sensor vs plant fault with causal alternatives; evaluate false alarms, detection delay, blind spots and common-mode corruption |
| Planning | rule baseline, robust MPC, stochastic MPC, mixed-integer scheduler, constraint programming | lexicographic safety then resource utility; robust feasibility check, solver timeout, independent fallback; benchmark against simple baselines |
| Learned policy | system ID, ensembles, physics-informed networks, offline constrained RL, model-based RL | offline only initially; suppress extrapolation; compare robust closed-loop performance; policy proposes, assurance admits |
| Mission executive | hierarchical task networks, temporal planning, typed skill registry, RAG LLM | local approved procedures, no free-form commands or credentials; deterministic intent output, bounded inference resources |
| Runtime assurance | invariant checker, reachability, barrier certificates, Simplex-style verified backup | prove assumptions, independence, transition conditions and fallback availability; do not equate toy bounds with assurance |
| Coordination | contract net, centralized arbitration, distributed planning, Vibe packages | resolved resource conflicts, consistent world snapshots, non-reusable authority and auditable disagreement |
| Evidence | deterministic event sourcing, signed checkpoints, append-only external replication | verify schema, order, gap, revision and signer; independently reproduce results; never treat hashes as authenticity |
| Hardware | diverse redundant controllers, ECC, watchdogs, segmented buses, redundant power | radiation and common-cause hazard analysis; independently qualify each component and fault containment region |
| Tooling | Rust core, Python experimentation, specialist model runtimes, Trick/JEOD candidates, FMI/co-simulation interfaces | define stable versioned schemas first; differential replay before replacing reference model; compatibility not assumed |

### Validation metrics

Detection delay and false-alarm rate per fault; coverage of fault classes and cross-subsystem combinations; unsafe proposal rejection and safe proposal false rejection; time below reserve targets; resource loss and recovery efficiency; maximum invariant residual; recovery success, blackout/compute budget; uncertainty calibration; interrupted/replayed task consistency; controller latency and worst-case execution time in a future qualified implementation. Use seeded workload generation, held-out fault families and adversarial cases. A large run count alone is not validation; establish fidelity, hazard coverage and independent evidence first.

### Digital twin fidelity ladder

1. Discrete inventories (current).
2. Unit-aware mass/element and energy conservation across multiple compartments, gas partial pressures, thermal/humidity, equipment dynamics, feedback delays.
3. Validated water/waste processing and chemical reaction models, heat generation/rejection, physically coupled solar/storage and power delivery.
4. Calibrated biological growth, substrates and nutrients, respiration, transpiration, microbes, ecological instability and uncertainty ensembles.
5. Space environment and vehicle dynamics with separately validated flight simulator interface.
6. Human factors, procedures, delayed communications and autonomy stress testing; simulated crew only.
7. Independently reviewed software-in-loop then hardware-in-loop with non-hazardous, unoccupied equipment. Separate external hazard analysis and approvals are prerequisites.

No training corpus or model weights are shipped. Synthetic runs can support future supervised forecasting and anomaly learning; split by entire scenario families and time windows, not randomly adjacent ticks. Never automatically feed a learned policy back into the safety gate.

## Local compute direction

WaveLab is a sensible development target, not a flight-hardware analog. Use CPU for deterministic reference execution and optional GPU for batched rollouts/training after profiling. A Rust implementation should be tested against versioned golden mission records, including exact discrete decisions and toleranced numeric state. Use a separate process and least-privilege typed IPC for experimental models; no direct actuator or real-world network access. Future flight compute selection needs qualified engineering review rather than assuming desktop GPU or OS reliability.
