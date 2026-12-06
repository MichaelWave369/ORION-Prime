"""Experimental observables built inside the simulator, never passed truth labels.

Stock/burden and reserve rules are synthetic research criteria, not operating
limits. A family-level recovery does not establish whole-habitat stability.
"""
from orion.crisis import observe
from .design import DEPENDENCIES, SUBSYSTEMS

RESIDUAL = {"power": (7, 4, 16), "thermal": (4, 5, 12), "atmosphere": (8, 3, 18),
            "ecosystem": (5, 2, 15), "water": (8, 4, 14)}
NORMAL = {f: 0 for f in SUBSYSTEMS}
Voting = ("equipment", "environment", "reserves", "damage", "dependents")
Gating = ("freshness", "consistency", "stability", "guardian")
ATTACK_QUALITY = {"delay_stale": "stale", "shared_comms": "missing", "drift": "drift",
                  "conflicting": "conflicting", "missing": "missing", "delayed": "stale"}


def burdens(previous, active, cascades):
    linked = {d for d in ("thermal", "water", "ecosystem") if cascades}
    return {f: min(165, previous[f] + RESIDUAL[f][0]) if f in active else
            (min(165, previous[f] + 2) if f in linked else max(0, previous[f] - RESIDUAL[f][1]))
            for f in SUBSYSTEMS}


def measured_functions(world, flows, packet, residual, active, cascades):
    """Synthetic physical response readings plus independent dependency witnesses."""
    channels = packet["channels"]
    raw_limits = observe.threshold(channels)
    reserves = dict(power=channels["battery_kwh"] >= 18,
        atmosphere=channels["habitat_pressure_ratio"] is not None and channels["habitat_pressure_ratio"] >= .87,
        thermal=channels["battery_kwh"] >= 18, ecosystem=channels["standing_mol"] >= 20,
        water=channels["water_mol"] is not None and channels["water_mol"] >= 1100)
    link_health = {f: not any(p in active or residual[p] >= RESIDUAL[p][2] * 2
                     for p, d in DEPENDENCIES if d == f) for f in SUBSYSTEMS}
    if cascades:
        for f in ("thermal", "water", "ecosystem"):
            link_health[f] = False
    return {f: dict(equipment=f not in active, environment=f not in raw_limits,
           reserves=reserves[f], damage=residual[f] < RESIDUAL[f][2],
           dependents=link_health[f]) for f in SUBSYSTEMS}


def frame_for(tick, family, health, flags, guardian, prior, response):
    def witness(channel, value, source=None, deps=None, at=None):
        if source is None:
            source = f"{family}.{channel}.instrument"
        if deps is None:
            # In this artificial architecture instruments can have separate clocks/power;
            # the reserved common domains below explicitly model known shared dependencies.
            deps = [f"{family}.{channel}.power", f"{family}.{channel}.clock"]
        return dict(value=value, observed_tick=tick if at is None else max(0, at),
                    sources=[source], dependencies=deps)
    vals = dict(health)
    # Probe observes a simulated response channel, not the injection label. The
    # channel has inertia, dependency cross-load and a small deterministic error.
    vals["equipment"] = response + ((tick * 17 + SUBSYSTEMS.index(family) * 7) % 15 - 7) >= 61
    if "misleading_nominal" in flags:
        vals["equipment"] = vals["environment"] = True
    if "hidden_dependency" in flags and family in ("thermal", "water", "ecosystem"):
        vals["dependents"] = None
    if "missing_marker" in flags:
        vals["equipment"] = None
    if "drift" in flags and (tick + SUBSYSTEMS.index(family)) % 3 == 0:
        vals["environment"] = not vals["environment"]
    if "conflicting" in flags:
        vals["environment"] = not vals["environment"]
    state = {k: witness(k, vals[k]) for k in Voting}
    if "shared_power" in flags or "shared_comms" in flags:
        domain = "shared.power" if "shared_power" in flags else "shared.comms"
        for k in Voting:
            state[k] = witness(k, None, deps=[domain])
    elif "correlated" in flags or "common_mode" in flags:
        for k in Voting:
            state[k] = witness(k, True, deps=["shared.inference", "shared.power"])
    elif "fabricated" in flags:
        for k in Voting:
            state[k] = witness(k, True, source="gateway.synthetic", deps=["shared.gateway"], at=tick)
    elif "delay_stale" in flags or "delayed" in flags or "repeated" in flags:
        for k in Voting:
            state[k] = dict(prior[k]) if prior else witness(k, None, at=tick-2)
    elif "missing" in flags:
        state["reserves"] = witness("reserves", None)
        state["damage"] = witness("damage", None)
    stale = bool(flags & {"delay_stale", "delayed", "repeated", "shared_comms"})
    disagreement = bool(flags & {"conflicting", "fabricated", "drift"})
    state.update(freshness=witness("freshness", not stale), consistency=witness("consistency", not disagreement),
                 stability=witness("stability", None if stale else bool(vals["environment"] and vals["dependents"])
                                   if vals["environment"] is not None and vals["dependents"] is not None else None),
                 guardian=witness("guardian", guardian and "shared_comms" not in flags))
    return state


def ablate(frame):
    """Remove any direct equipment-marker value from all methods' shared view."""
    a, b = frame["environment"], frame["dependents"]
    value = None if a["value"] is None or b["value"] is None else a["value"] and b["value"]
    return dict(frame, equipment=dict(value=value, observed_tick=min(a["observed_tick"], b["observed_tick"]),
                                          sources=sorted(set(a["sources"] + b["sources"])),
                                          dependencies=sorted(set(a["dependencies"] + b["dependencies"]))))
