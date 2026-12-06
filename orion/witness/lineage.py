"""Bounded lineage validation against an independently supplied fixture registry.

A seal binds bytes. Even verified fixture lineage cannot authenticate a sensor,
prove an observation true, or authorize an action.
"""
from collections.abc import Mapping
import hashlib
import json
import re
from types import MappingProxyType

from .native_graph import evaluate_graph

SCHEMA = "orion.first-witness.lineage.v1"
FRAME_SCHEMA = "orion.first-witness.frame.v1"
REGISTRY_SCHEMA = "orion.first-witness.registry.v1"
KINDS = frozenset(("source", "sensor", "origin", "power", "comms", "communication", "controller",
                   "calibration", "derived", "model", "unknown"))
VOTERS = ("equipment", "environment", "reserves", "damage", "dependents")
CHANNELS = VOTERS + ("freshness", "consistency", "stability", "guardian")
MAX_NODES = 64
MAX_CHANNELS = 12
MAX_INT = 2**63 - 1
_ID = re.compile(r"[A-Za-z0-9_.:/-]{1,128}")
_SHA = re.compile(r"[a-f0-9]{64}")
_FRAME_FIELDS = {"sequence", "observed_tick", "nodes", "witnesses", "sha256"}
_NODE_FIELDS = {"id", "kind", "parents"}
_WITNESS_FIELDS = {"channel", "source", "value", "observed_tick"}


def _name(value):
    return type(value) is str and _ID.fullmatch(value) is not None


def _tick(value):
    return type(value) is int and 1 <= value <= MAX_INT


def _digest(item):
    payload = json.dumps(item, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                         allow_nan=False).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def seal(frame):
    """Canonical payload checksum, not a signature; allow deliberate test re-sealing."""
    if type(frame) is not dict:
        raise ValueError("frame must be a dictionary")
    payload = {k: v for k, v in frame.items() if k != "sha256"}
    return dict(payload, sha256=_digest(payload))


def _nodes(rows):
    if type(rows) not in (list, tuple) or not 1 <= len(rows) <= MAX_NODES:
        raise ValueError("invalid_node_count")
    graph = {}
    for row in rows:
        if type(row) is not dict or set(row) != _NODE_FIELDS:
            raise ValueError("invalid_node_shape")
        identifier, kind, parents = row["id"], row["kind"], row["parents"]
        if not _name(identifier) or type(kind) is not str or kind not in KINDS:
            raise ValueError("invalid_node_identity")
        if type(parents) not in (list, tuple) or len(parents) > MAX_NODES or any(
                not _name(p) for p in parents):
            raise ValueError("invalid_parent_shape")
        if len(set(parents)) != len(parents):
            raise ValueError("duplicate_parent")
        normalized = (kind, tuple(sorted(parents)))
        if identifier in graph:
            raise ValueError("duplicate_node" if normalized == graph[identifier] else "conflicting_node")
        graph[identifier] = normalized
    for _, parents in graph.values():
        if any(p not in graph for p in parents):
            raise ValueError("unresolved_parent")
    return dict(sorted(graph.items()))


def _evaluate(graph, sources):
    indices = {name: i for i, name in enumerate(graph)}
    parents = [sum(1 << indices[p] for p in ancestry) for _, ancestry in graph.values()]
    return evaluate_graph(parents=parents, witnesses=[indices[s] for s in sources])


class Registry:
    """The caller supplies an externally pinned synthetic topology and channel bindings."""

    def __init__(self, nodes, required_channels=CHANNELS, *, voting_channels=None,
                 max_age=0, witness_sources=None):
        required_channels = tuple(required_channels)
        if voting_channels is None:
            voting_channels = tuple(c for c in required_channels if c in VOTERS)
        voting_channels = tuple(voting_channels)
        if not 1 <= len(required_channels) <= MAX_CHANNELS or any(
                not _name(c) for c in required_channels) or len(set(required_channels)) != len(required_channels):
            raise ValueError("invalid required channels")
        if any(not _name(c) for c in voting_channels) or len(set(voting_channels)) != len(voting_channels) or (
                set(voting_channels) - set(required_channels)):
            raise ValueError("invalid voting channels")
        if type(max_age) is not int or not 0 <= max_age <= MAX_INT:
            raise ValueError("invalid maximum observation age")
        graph = _nodes(nodes)
        if _evaluate(graph, [])["status"] != "VALID":
            raise ValueError("invalid fixture registry topology")
        if witness_sources is not None and (not isinstance(witness_sources, Mapping)
                                            or set(witness_sources) != set(required_channels)):
            raise ValueError("fixture registry requires every channel binding")
        bindings = {}
        for channel, allowed in (witness_sources or {}).items():
            if type(allowed) is str:
                allowed = (allowed,)
            if type(allowed) not in (tuple, list, set, frozenset) or not allowed or (
                    len(allowed) > MAX_NODES or any(not _name(s) or s not in graph for s in allowed)):
                raise ValueError("invalid fixture source binding")
            bindings[channel] = tuple(sorted(set(allowed)))
        self.nodes = MappingProxyType(graph)
        self.required_channels = required_channels
        self.voting_channels = voting_channels
        self.max_age = max_age
        self.witness_sources = MappingProxyType(bindings)
        self.sha256 = _digest(dict(schema=REGISTRY_SCHEMA, nodes=graph, bindings=bindings,
                                   max_age=max_age, required_channels=required_channels,
                                   voting_channels=voting_channels))


def _rows(raw, allowed, graph):
    if type(raw) not in (list, tuple) or len(raw) > MAX_CHANNELS:
        raise ValueError("invalid_witness_count")
    found = {}
    for row in raw:
        if type(row) is not dict or set(row) != _WITNESS_FIELDS:
            raise ValueError("invalid_witness_shape")
        channel, source = row["channel"], row["source"]
        if not _name(channel) or channel not in allowed:
            raise ValueError("unrecognized_channel")
        if not _name(source) or source not in graph:
            raise ValueError("unresolved_witness_source")
        value, tick = row["value"], row["observed_tick"]
        if value is not None and type(value) is not bool:
            raise ValueError("invalid_witness_value")
        if tick is not None and not _tick(tick):
            raise ValueError("invalid_witness_tick")
        if channel in found:
            raise ValueError("duplicate_witness" if row == found[channel] else "conflicting_witness")
        found[channel] = row
    return {key: found[key] for key in allowed if key in found}


def _groups(voters, ancestry):
    """Connected components of shared provenance, including transitive links."""
    remain = list(voters)
    result = []
    while remain:
        group = [remain.pop(0)]
        ancestors = set(ancestry[group[0]])
        cursor = 0
        while cursor < len(group):
            node = group[cursor]
            for peer in tuple(remain):
                if ancestry[node].intersection(ancestry[peer]):
                    remain.remove(peer)
                    group.append(peer)
                    ancestors.update(ancestry[peer])
            cursor += 1
        result.append(dict(channels=sorted(group), ancestry=sorted(ancestors)))
    return result


class Engine:
    """State tracks verified sequence order per feed; payloads cannot supply the registry."""

    def __init__(self, registry=None):
        if registry is not None and type(registry) is not Registry:
            raise ValueError("registry must be independently constructed")
        self.registry = registry
        self._sequence = 0
        self._last_tick = 0

    def step(self, tick, frame):
        if not _tick(tick) or tick <= self._last_tick:
            raise ValueError("lineage ticks must be positive and strictly increasing")
        self._last_tick = tick
        registry = self.registry
        required = registry.required_channels if registry else CHANNELS
        voting = registry.voting_channels if registry else VOTERS
        max_age = registry.max_age if registry else 0
        out = dict(schema=SCHEMA, tick=tick, state="REJECTED", eligible=False,
                   registry_sha256=registry.sha256 if registry else None,
                   payload_sha256=None, sequence=None, independent_count=0,
                   groups=[], failures=[], channels={}, payload_integrity=None,
                   topology_verified=False, observation_truth_verified=False,
                   simulation_only=True, execution_authority=False)
        try:
            if type(frame) is not dict or set(frame) not in (_FRAME_FIELDS, _FRAME_FIELDS | {"schema"}):
                raise ValueError("invalid_frame_shape")
            if frame.get("schema", FRAME_SCHEMA) != FRAME_SCHEMA:
                raise ValueError("invalid_frame_schema")
            if not _tick(frame["sequence"]) or not _tick(frame["observed_tick"]):
                raise ValueError("invalid_frame_clock")
            if type(frame["sha256"]) is not str or _SHA.fullmatch(frame["sha256"]) is None:
                raise ValueError("invalid_payload_digest")
            # Bound/validate untrusted data shape before serializing it.
            graph = _nodes(frame["nodes"])
            readings = _rows(frame["witnesses"], required, graph)
            if seal(frame)["sha256"] != frame["sha256"]:
                out["payload_integrity"] = False
                raise ValueError("payload_digest_mismatch")
            out.update(payload_integrity=True, payload_sha256=frame["sha256"],
                       sequence=frame["sequence"])
            paths = _evaluate(graph, [r["source"] for r in readings.values()])
            if paths["status"] != "VALID":
                raise ValueError("topology_" + paths["reason"])
            if registry is not None and graph != registry.nodes:
                raise ValueError("fixture_topology_mismatch")
            out["topology_verified"] = registry is not None
            if registry is not None and registry.witness_sources and any(
                    v["source"] not in registry.witness_sources[k] for k, v in readings.items()):
                raise ValueError("fixture_channel_binding_mismatch")
        except ValueError as e:
            out["failures"] = [str(e)]
            return out

        trusted = registry is not None and bool(registry.witness_sources)
        out["state"] = "VERIFIED_FIXTURE" if trusted else "DECLARED_ONLY"
        failures = out["failures"]
        sequence = frame["sequence"]
        valid_sequence = sequence > self._sequence
        frame_age = tick - frame["observed_tick"]
        valid_frame_clock = 0 <= frame_age <= max_age
        if not valid_sequence:
            failures.append("sequence_replay_or_reorder")
        if frame_age < 0:
            failures.append("future_frame")
        elif not valid_frame_clock:
            failures.append("stale_frame")
        if valid_sequence and valid_frame_clock:
            if sequence != self._sequence + 1:
                failures.append("sequence_gap")
            self._sequence = sequence
        names = tuple(graph)
        provenance = {}
        for channel, bits in zip(readings, paths["witness_masks"], strict=True):
            provenance[channel] = {name for i, name in enumerate(names) if bits & (1 << i)}
        for name in required:
            row = readings.get(name)
            if row is None:
                failures.append(name + ":absent")
                out["channels"][name] = dict(source=None, value=None, observed_tick=None,
                                             status="absent", sources=[], dependencies=[])
                continue
            source, at = row["source"], row["observed_tick"]
            ancestors = provenance[name]
            value = row["value"]
            if not valid_sequence or not valid_frame_clock or "sequence_gap" in failures:
                status = "frame_unqualified"
            elif at is not None and (at > tick or at > frame["observed_tick"]):
                status = "future"
            elif at is not None and tick - at > max_age:
                status = "stale"
            elif any(graph[ancestor][0] == "unknown" for ancestor in ancestors):
                status = "unresolved_ancestry"
            elif value is None or at is None:
                status = "absent"
            else:
                status = "valid" if trusted else "declared"
            if status not in {"valid", "declared"}:
                failures.append(f"{name}:{status}")
            out["channels"][name] = dict(source=source, value=value if status == "valid" else None,
                                         observed_tick=at, status=status,
                                         sources=[source] if status == "valid" else [],
                                         dependencies=sorted(ancestors - {source}) if status == "valid" else [])
        candidates = [name for name in voting if out["channels"][name]["status"] == "valid"]
        out["groups"] = _groups(candidates, provenance)
        out["independent_count"] = len(out["groups"])
        if len(out["groups"]) < 3:
            failures.append("insufficient_independent_witnesses")
        if not trusted:
            failures.append("lineage_not_independently_registered")
        out["eligible"] = trusted and not failures
        return out
