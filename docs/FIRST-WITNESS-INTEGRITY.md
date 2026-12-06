# First Witness Integrity

**Simulation only. No actuation, inferred authority or physical validation.**

A plausible declared witness graph is not necessarily correct. A canonical digest binds the exact frame bytes; an independent fixture registry additionally pins graph and channel-source bindings. A fresh, complete line of evidence can match both and still be wrong if unobserved infrastructure is shared. The paired unknown-world case makes this limit explicit.

1. **Raw observations:** channel value or absent, sample tick, ordered sequence, source ID and declared node parents. A bounded parser rejects malformed shape, clock inconsistencies, replay, sequence gaps, cycles and scope mismatches. Unverified metadata is not converted into an independent vote.
2. **Lineage:** typed graph, structural verification against the externally constructed synthetic fixture registry, transitive ancestor closure and independent groups. A common controller, clock, power, communications path, origin, calibration or model can collapse multiple apparent readings to one domain.
3. **Evidence:** cryptographic integrity alone says nothing about environmental accuracy. The witness checks refuse a re-sealed frame that contradicts the registry. Unknown and indistinguishable cases remain unknown. No real signing, credential use or authentication was implemented.
4. **Advisory state:** loss of required evidence immediately revokes a supported recovery observation. E separately marks degraded observability, temporarily unavailable evidence, conflict, unresolved state, suspected relapse and corroborated relapse. It requires at least the inherited six clean samples and quorum of three independent groups, plus an extra clean confirmation tick. Physical relapse assertions require two independent negative groups over two consecutive ticks. This trades lower duplicate noise for weaker sensitivity to brief or single-signal hazards.
5. **Safety:** the original deterministic thresholds, raw audit and safety monitor are unchanged. E cannot alter the world or inhibit a safety alarm. Physical truth remains only in the simulator and scorer. Absence of a corroborated relapse is not evidence of safety.

A/B/C are the inherited threshold, causal and First Recovery witness implementations adapted to the same new packet. D uses registry-validated recovery witnesses. E additionally separates evidence invalidation from physical relapse and deduplicates a still-open recovery cycle. The trust-anchor ablation removes the pinned registry while keeping the same measured values; D/E abstain, rather than trusting declarations.

The cold suite checks continuation after explicit evidence invalidation, loss of Guardian, changing lineage, common-mode conditions and suspected/corroborated physical relapse. It replays a pinned prefix before continuing in an independent process. See [validation](FIRST-WITNESS-INTEGRITY-VALIDATION.md) for the complete limits and results.

Open [the offline viewer](first-witness-integrity-observatory.html) locally and import the campaign, timeline shards, forensic, raw audit and restart reports. The Observatory renders evidence and does not authenticate it.
