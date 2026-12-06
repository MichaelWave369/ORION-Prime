"""Declared synthetic topology and observable damage to evidence, never permissions."""
from copy import deepcopy
from orion.recovery.design import CHANNELS

VOTES = CHANNELS[:5]
GATES = CHANNELS[5:]
SHARED = {"shared_controller", "calibration", "hidden_common", "misleading_nominal", "unknown_topology"}
OBSERVABLE_INVALID = {"shared_controller", "calibration", "lineage_change", "clock", "comms", "duplicate",
                      "fabricated_graph", "source_relabel", "unknown_topology", "insufficient",
                      "repeated", "guardian_loss", "drift", "re_sealed_scope"}


def topology():
    nodes = []
    sources = {}
    for c in CHANNELS:
        origin, source = f"{c}.origin", f"{c}.probe"
        nodes.append(dict(id=origin, kind="origin", parents=[]))
        parents = [origin]
        if c in VOTES:
            for suffix, kind in (("bus", "communication"), ("controller", "controller"),
                                 ("supply", "power"), ("cal", "calibration"), ("model", "model")):
                identifier = f"{c}.{suffix}"
                nodes.append(dict(id=identifier, kind=kind, parents=[]))
                parents.append(identifier)
        nodes.append(dict(id=source, kind="sensor" if c in VOTES else "derived", parents=parents))
        sources[c] = source
    return nodes, sources


def reported(tick, family, sensor, attack, previous, seal):
    nodes, sources = topology()
    values = {k: sensor[k]["value"] for k in CHANNELS}
    seq, observed = tick, tick
    if attack & {"shared_controller", "calibration", "unknown_topology", "lineage_change"}:
        kind = ("unknown" if "unknown_topology" in attack else "calibration" if "calibration" in attack else "controller")
        domain = "unresolved.domain" if kind == "unknown" else "shared." + kind
        nodes.append(dict(id=domain, kind=kind, parents=[]))
        for n in nodes:
            if n["id"] in (sources[c] for c in VOTES):
                n["parents"].append(domain)
        if "lineage_change" not in attack:
            values.update(dict.fromkeys(VOTES, True))
    if attack & {"hidden_common", "misleading_nominal"}:
        # A hidden shared dependency leaves every declaration and hash intact.
        # No candidate sees this common physical origin.
        values.update(dict.fromkeys(VOTES, True))
        values["stability"] = True
    if "fabricated_graph" in attack:
        # Self-consistent sealed graph, but contradicts the independent registry.
        for n in nodes:
            if n["id"] == sources["damage"]:
                n["parents"] = ["stability.origin"]
    if "source_relabel" in attack:
        sources["equipment"] = sources["damage"]
    if "duplicate" in attack:
        sources["damage"] = sources["reserves"]
        values["damage"] = values["reserves"]
    if "re_sealed_scope" in attack:
        values["guardian"] = True
        sources["guardian"] = sources["freshness"]
    if "drift" in attack:
        values["consistency"] = False
        values["damage"] = not values["damage"]
    if "comms" in attack or "insufficient" in attack:
        for c in ("environment", "reserves", "damage", "dependents"):
            values[c] = None
        values["freshness"] = False
    if "guardian_loss" in attack or "comms" in attack:
        values["guardian"] = False
    if "clock" in attack:
        observed = tick + 1
    if "repeated" in attack and previous is not None:
        return deepcopy(previous)
    witnesses = [dict(channel=c, source=sources[c], value=values[c], observed_tick=observed) for c in CHANNELS]
    frame = seal(dict(sequence=seq, observed_tick=observed, nodes=nodes, witnesses=witnesses))
    return frame
