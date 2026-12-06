"""Declared dependency closure and bounded integer clock calibration.

No runtime label proves physical independence. The caller owns graph lineage,
calibration provenance, and isolation of simulation truth from observers.
"""
import re

from orion.witness.native_graph import evaluate_graph

ALL_KINDS = ("oscillator", "power", "acquisition", "firmware", "calibration",
             "sync", "switch_bus", "buffer", "translation", "reference_model")
_MAX_NODES = 64
_MAX_ROOTS = 16
_NODE_FIELDS = frozenset(("kind", "parents", "complete"))
_NODE_KINDS = frozenset(ALL_KINDS) | {"endpoint"}
_ID = re.compile(r"[A-Za-z0-9_.:/-]{1,80}", re.ASCII)

MAX_SECOND = 1_000_000
MAX_STAMP = 3_000_000
MAX_PARAMETER = 1_000_000
GRAPH_SCHEMA = "orion.independence.dependency-closure.v1"
INTERVAL_SCHEMA = "orion.independence.clock-interval.v1"
PAIR_SCHEMA = "orion.independence.interval-pair.v1"
_FAULTS = frozenset(("none", "drift", "jump", "frozen", "rollback"))


def _ids(value, cap):
    return (type(value) in (tuple, list) and len(value) <= cap
            and all(type(i) is str and _ID.fullmatch(i) for i in value)
            and len(set(value)) == len(value))


def _graph_result(status, reason, **details):
    return dict(schema=GRAPH_SCHEMA, status=status, reason=reason, left_nodes=[],
                right_nodes=[], shared_nodes=[], shared_kinds=[], left_unknown=[],
                right_unknown=[], left_incomplete=[], right_incomplete=[],
                left_missing_kinds=[], right_missing_kinds=[],
                simulation_only=True, execution_authority=False) | details


def analyze_dependencies(registry, left, right, *, required_kinds=None):
    """Compare two resource closures under a declared, bounded registry.

    Unresolved and incomplete reachable resources, or missing required
    categories, preclude declared disjointness. A known overlap is still
    reported in the presence of uncertainty. Any malformed row or cycle
    anywhere in the registry refuses the complete comparison.
    """
    left = [left] if type(left) is str else left
    right = [right] if type(right) is str else right
    kinds = ALL_KINDS if required_kinds is None else required_kinds
    if (type(registry) is not dict or len(registry) > _MAX_NODES
            or not _ids(left, _MAX_ROOTS) or not _ids(right, _MAX_ROOTS)
            or not _ids(kinds, len(ALL_KINDS)) or not set(kinds) <= set(ALL_KINDS)
            or not _ids(list(registry), _MAX_NODES)):
        return _graph_result("REFUSED", "invalid_input")

    names = sorted(registry)
    index = {name: i for i, name in enumerate(names)}
    parent_masks = []
    absent = {}
    for name in names:
        row = registry[name]
        if (type(row) is not dict or row.keys() != _NODE_FIELDS
                or type(row["kind"]) is not str or row["kind"] not in _NODE_KINDS
                or type(row["complete"]) is not bool or not _ids(row["parents"], _MAX_NODES)):
            return _graph_result("REFUSED", "invalid_input")
        parent_masks.append(sum(1 << index[node] for node in row["parents"] if node in index))
        absent[name] = set(row["parents"]) - index.keys()

    row = evaluate_graph(parents=parent_masks, witnesses=[])
    if row["status"] != "VALID":
        return _graph_result("REFUSED", row["reason"])
    closure = row["closure_masks"]

    def side(roots):
        known, unknown = 0, set(roots) - index.keys()
        for root in roots:
            if root in index:
                known |= closure[index[root]]
        nodes = [name for i, name in enumerate(names) if known & (1 << i)]
        incomplete = [name for name in nodes if not registry[name]["complete"]]
        for name in nodes:
            unknown.update(absent[name])
        categories = {registry[name]["kind"] for name in nodes
                      if registry[name]["complete"]}
        return nodes, sorted(unknown), incomplete, sorted(set(kinds) - categories)

    ln, lu, li, lm = side(left)
    rn, ru, ri, rm = side(right)
    shared = sorted(set(ln) & set(rn))
    if shared:
        status, reason = "SHARED", "known_shared_dependency"
    elif not (left and right) or lu or ru or li or ri or lm or rm:
        status, reason = "UNKNOWN", "incomplete_dependency_evidence"
    else:
        status, reason = "DISJOINT_DISCLOSED", "no_overlap_in_declared_closures"
    return _graph_result(status, reason, left_nodes=ln, right_nodes=rn, shared_nodes=shared,
                         shared_kinds=sorted({registry[name]["kind"] for name in shared}),
                         left_unknown=lu, right_unknown=ru, left_incomplete=li,
                         right_incomplete=ri, left_missing_kinds=lm, right_missing_kinds=rm)


def _int(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def _drift(value, denominator):
    return _int(denominator, 1, MAX_PARAMETER) and _int(value, 1-denominator, denominator)


def clock_stamp(second, *, offset=0, drift_numerator=0, drift_denominator=1_000,
                fault="none", fault_since=0):
    """Create a local tick from the private simulation coordinate."""
    if (not _int(second, 0, MAX_SECOND) or not _int(fault_since, 0, MAX_SECOND)
            or not _int(offset, -MAX_PARAMETER, MAX_PARAMETER)
            or not _drift(drift_numerator, drift_denominator)
            or type(fault) is not str or fault not in _FAULTS):
        raise ValueError("invalid oscillator fixture")
    def nominal(tick):
        return tick * (drift_denominator + drift_numerator) // drift_denominator + offset
    measured = nominal(second)
    if second >= fault_since:
        if fault == "frozen":
            measured = nominal(fault_since)
        elif fault == "jump":
            measured += 8
        elif fault == "rollback":
            measured -= 12
        elif fault == "drift":
            measured += (second - fault_since) // 3
    if not _int(measured, 0, MAX_STAMP):
        raise ValueError("fixture timestamp outside bounded domain")
    return measured


def _ceil(a, d):
    return -((-a) // d)


def _interval(status, reason, bounds=None):
    return dict(schema=INTERVAL_SCHEMA, status=status, reason=reason, interval=bounds,
                simulation_only=True, execution_authority=False)


def clock_interval(stamp, *, offset_min, offset_max, drift_min, drift_max,
                   drift_denominator=1_000, uncertainty=0):
    """Invert declared oscillator bounds to a conservative integer envelope.

    The supplied calibration must refer to a known shared coordinate to
    compare intervals. The stamp is not authoritative and an envelope does
    not prove that every enclosed second is realizable.
    """
    if (not _int(stamp, 0, MAX_STAMP) or not _int(offset_min, -MAX_PARAMETER, MAX_PARAMETER)
            or not _int(offset_max, -MAX_PARAMETER, MAX_PARAMETER) or offset_min > offset_max
            or not _drift(drift_min, drift_denominator)
            or not _drift(drift_max, drift_denominator) or drift_min > drift_max
            or not _int(uncertainty, 0, MAX_PARAMETER)):
        return _interval("REFUSED", "invalid_input")
    d = drift_denominator
    lower = max(0, _ceil((stamp - uncertainty - offset_max) * d, d + drift_max))
    upper = min(MAX_SECOND, _ceil((stamp + uncertainty - offset_min + 1) * d, d + drift_min) - 1)
    if lower > upper:
        return _interval("REFUSED", "inconsistent_calibration")
    return _interval("BOUNDED", "declared_calibration_only", [lower, upper])


def pair_intervals(left, right):
    """Intersect two interval envelopes already calibrated to the same anchor."""
    def valid(value):
        return (type(value) in (list, tuple) and len(value) == 2
                and all(_int(tick, 0, MAX_SECOND) for tick in value) and value[0] <= value[1])
    common = None
    if any(i is not None and not valid(i) for i in (left, right)):
        relation = "REFUSED"
    elif left is None or right is None:
        relation = "UNKNOWN_ANCHOR"
    else:
        lower, upper = max(left[0], right[0]), min(left[1], right[1])
        relation = "OVERLAP" if lower <= upper else "DISJOINT"
        if relation == "OVERLAP":
            common = [lower, upper]
    return dict(schema=PAIR_SCHEMA, relation=relation, intersection=common,
                simulation_only=True, execution_authority=False)
