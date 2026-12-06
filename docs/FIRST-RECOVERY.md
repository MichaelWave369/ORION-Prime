# First Recovery

**Simulation only. No equipment interfaces, operational controls, approval, or execution authority.**

This phase asks whether a simulated subsystem has actually recovered, not whether one measurement is nominal. Equipment restoration, local recovery and whole-habitat stability have different clocks. Additional dimensionless burdens and instrument models simulate reserve depletion, inherited pressure and atmosphere deficits, thermal/crop/water residue and unhealthy dependencies. The models are not calibrated or biological validation.

## Architecture

- The inherited simulation advances once per hour and retains the original deterministic limits and raw threshold/Council/watchdog alarm streams. None of the advisory candidate outputs enters the plant transition.
- Independent truth records include actual injected conditions and separate (unobserved) readiness, local hazard and recovery windows. Observers receive only the shared packet. The five modeled subsystems are atmosphere, thermal, power, water and ecosystem; information/transport faults can affect any witness.
- Five voting families report equipment response, environmental stability, reserves, residual burden and dependent health. Freshness, consistency, sustained-stability and Guardian are required nonvoting witnesses. The verifier groups transitive shared sources and dependency domains, then requires at least three distinct independent voting groups and all nine healthy fresh witnesses for six successive ticks.
- First Recovery distinguishes active failure, apparent restoration, recovery candidate, stabilizing, independent verification pending, verified simulated recovery, degraded-but-stable, relapse and indeterminate. Each row preserves tick, previous/current state, observed evidence and ancestry, missing evidence and explicit invalidation reasons. The expiring evidence contract binds snapshot and sample digests, incident and subsystem, model and limit-policy identifiers, witness dependencies and current uncertainty. It is neither a signature nor a grant. Missing provenance or stale, contradicted or repeated evidence does not authorize a claim.
- E extends D with passive relapse follow-up. After a previously verified state, two successive fresh physically unhealthy verdicts produce a correlated relapse alert. Loss of evidence alone is neither recovery nor a new physical fault. Incorrect or shared sensor evidence can still cause false relapse or premature declarations, even with these controls.

## Comparison and persistence

A uses the inherited threshold decisions with immediate clear; B uses the frozen watchdog-assisted projection and a three-hour clear plus transport checks; C uses the frozen causal incident reducer on the new packet with its original three-hour clean requirement; D uses independent witnesses; E adds relapse follow-up. These are declared adapters, not comparisons to old campaign scores or claims of operational authorization.

The optional direct equipment marker is replaced in the ablation for all five candidates with a correlated environment/dependency proxy. That proxy does not receive an independent vote. Legacy candidates ignore this optional marker. Even in the ablation, other synthetic health and dependency channels remain informative.

The integrated simulator cold-resumes by deterministic regeneration and validation of the complete pinned prefix, then continuation in the same newly reconstructed generator, not by trusting serialized Python state. The uninterrupted and resumed output and all five chains are compared exactly. The previous durable file remains the only recovery source after a staged write interruption. Two independently reproduced outputs are not certification of storage durability.

Open [the Recovery Observatory](first-recovery-observatory.html) locally and load the campaign, four timeline shards, alarm audit, and restart report from [the evidence folder](evidence/first-recovery/). The viewer does not attest authenticity; use [the validation commands](FIRST-RECOVERY-VALIDATION.md) to compare bytes and rerun the experiment.
