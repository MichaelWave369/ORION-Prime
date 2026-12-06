"""Synthetic residual-damage and experimental instrumentation, separate from diagnosis.

Residual burden is a dimensionless simulated state parallel to the existing
plant, not a measured value or a changed environmental safety limit.
"""
from .design import DAMAGE, DEPENDENCIES, FAMILIES


def advance(previous, active, flags):
    """Truth-only burden update: accumulates while directly degraded, decays after."""
    return {f: min(200, previous.get(f, 0) + DAMAGE[f][0])
            if f in active else max(0, previous.get(f, 0) - DAMAGE[f][1])
            for f in FAMILIES}


def consequences(active, burden, plant_cascades):
    latent = {(p, c) for p, c in DEPENDENCIES
              if (p in active or burden[p] >= DAMAGE[p][2] * 2) and c not in active}
    if plant_cascades:
        latent.update(("power", c) for c in ("thermal", "water", "ecosystem") if c not in active)
    return sorted(latent)


def instrument(tick, active, latest_burden, downstream, legacy_votes, flags, old):
    """Simulated current draw/loopback and independent symptom channel.

    Equipment marker models a lag-one instrument, with crosstalk/periodic
    error, never the fault schedule itself. A/B/C receive the complete
    packet too, but use their frozen projections.
    """
    rows = {}
    transport_fault = bool(flags & {"stale", "missing"})
    cascade_families = {child for _, child in downstream}
    for i, f in enumerate(FAMILIES):
        burden = latest_burden[f]
        # A noisy one-sample EMA stand-in for direct equipment response.
        actuator = 78 if f in active else (34 if f in cascade_families else 12)
        prior = old[f]["probe"] if old else 12
        probe = (3 * actuator + prior) // 4
        noise = (tick * 17 + i * 11) % 13 - 6
        interference = (tick + i * 3) % 47 == 0
        if interference:
            noise += 43
        marker = probe + noise >= 60
        symptom = burden + noise >= DAMAGE[f][2] or f in legacy_votes or f in cascade_families
        # Masks do not erase the existing raw alarms. The telemetry instrument
        # has its own clock and can report a missing/corrupt measurement.
        fresh = not transport_fault or f in ("telemetry", "integrity", "supervisor")
        consistent = not interference and ("conflicting" not in flags or f in ("telemetry", "integrity"))
        rows[f] = {"probe": probe, "marker": marker if fresh else None,
                   "symptom": symptom if fresh else None, "fresh": fresh,
                   "consistent": consistent}
    return rows
