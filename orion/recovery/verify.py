"""Deterministic shadow recovery decisions, never authority or proof of physical recovery."""
from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
import json
import re

from .native_contract import gate

SCHEMA = "orion.first-recovery.verifier.v1"
CONTRACT_SCHEMA = "orion.first-recovery.witness-contract.v1"
MODEL_VERSION = "orion.first-recovery.shadow-plant.v1"
LIMIT_POLICY = "orion.first-crisis.inherited-limits.v1"
INVALIDATION_CONDITIONS = ("nonconsecutive_samples", "claim_age_exceeded",
                           "any_required_channel_missing_stale_inconsistent_or_unhealthy",
                           "guardian_unavailable", "insufficient_independent_voting_groups",
                           "snapshot_digest_replayed", "fresh_physical_defect")
VOTERS = ("equipment", "environment", "reserves", "damage", "dependents")
GATES = ("freshness", "consistency", "stability", "guardian")
CHANNELS = VOTERS + GATES
MIN_INDEPENDENT = 3
REQUIRED_STREAK = 6
CLAIM_TTL = 2
VERIFIED = "VERIFIED_SIMULATED_RECOVERY"
INDETERMINATE = "INDETERMINATE"
_FIELDS = {"value", "observed_tick", "sources", "dependencies"}
_SHA256 = re.compile(r"[0-9a-f]{64}")


def _digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":")).encode("ascii")).hexdigest()


def _identifier(value):
    return type(value) is str and 0 < len(value) <= 256 and value.isascii() and all(
        33 <= ord(c) <= 126 for c in value)


def _lineage(items):
    if (type(items) not in (tuple, list) or len(items) > 32
            or any(not _identifier(x) for x in items)):
        raise ValueError("invalid or excessive witness provenance")
    return sorted(set(items))


def _witnesses(frame, tick):
    if type(frame) is not dict or set(frame) - set(CHANNELS):
        raise ValueError("invalid recovery witness frame channels")
    rows = {}
    for name in CHANNELS:
        if name not in frame:
            rows[name] = dict(value=None, observed_tick=None, sources=[],
                              dependencies=[], status="absent")
            continue
        row = frame[name]
        if type(row) is not dict or set(row) != _FIELDS:
            raise ValueError("malformed recovery witness row")
        value, age = row["value"], row["observed_tick"]
        if value is not None and type(value) is not bool:
            raise ValueError("recovery witnesses must be boolean or null")
        if age is not None and (type(age) is not int or age < 0):
            raise ValueError("invalid witness tick")
        sources, dependencies = _lineage(row["sources"]), _lineage(row["dependencies"])
        if age is not None and age > tick:
            status = "future"
        elif age is not None and age < tick:
            status = "stale"
        elif age is None or value is None:
            status = "absent"
        elif not sources:
            status = "missing_provenance"
        else:
            status = "healthy" if value else "unhealthy"
        rows[name] = dict(value=value, observed_tick=age, sources=sources,
                          dependencies=dependencies, status=status)
    return rows


def _healthy_groups(rows):
    """Compute transitive dependence, even through a nonvoting witness.

    An upstream label is not a vote. Distinct labels describe only declared
    independence, not sensor authentication or statistically independent readings.
    """
    chain = {name: set(row["sources"] + row["dependencies"])
             for name, row in rows.items() if row["sources"]}
    remaining = list(chain)
    groups = []
    while remaining:
        group = [remaining.pop(0)]
        ancestry = set(chain[group[0]])
        changed = True
        while changed:
            changed = False
            for name in tuple(remaining):
                if ancestry.intersection(chain[name]):
                    group.append(name)
                    remaining.remove(name)
                    ancestry.update(chain[name])
                    changed = True
        voters = sorted(v for v in group if v in VOTERS and rows[v]["status"] == "healthy")
        if voters:
            groups.append(dict(voters=voters, ancestry=sorted(ancestry),
                               linked_channels=sorted(group)))
    return groups


@dataclass
class _Track:
    family: str
    tick: int = 0
    state: str = INDETERMINATE
    opened: bool = False
    prior_verification: bool = False
    recent: list = field(default_factory=list)
    seen_snapshots: set = field(default_factory=set)
    claim: dict | None = None


class Engine:
    """Consume one monotonically ordered stream per incident identifier.

    Before a trusted physical defect there is no recovery claim. All nine
    witness channels are required; quality, Guardian and stability are gates,
    not independent votes. Gaps break the consecutive window. Past proof is
    evidence only and is invalidated when the current observations no longer
    support the conclusion.
    """

    def __init__(self):
        self._tracks = {}

    def step(self, tick, incident_id, family, frame, snapshot_sha256):
        if type(tick) is not int or tick <= 0:
            raise ValueError("invalid recovery tick")
        if not _identifier(incident_id) or not _identifier(family):
            raise ValueError("invalid incident or family identifier")
        if type(snapshot_sha256) is not str or not _SHA256.fullmatch(snapshot_sha256):
            raise ValueError("invalid snapshot SHA-256")
        witnesses = _witnesses(frame, tick)
        track = self._tracks.get(incident_id)
        if track is not None and (track.family != family or tick <= track.tick):
            raise ValueError("incident family mismatch or nonmonotonic tick")
        if track is None:
            track = self._tracks[incident_id] = _Track(family)
        preceding = track.state
        old_claim = track.claim
        gap = bool(track.tick and track.tick + 1 != tick)
        if gap:
            track.recent.clear()
        track.tick = tick
        replay = snapshot_sha256 in track.seen_snapshots
        track.seen_snapshots.add(snapshot_sha256)
        groups = _healthy_groups(witnesses)
        failures = [f"{name}:{row['status']}" for name, row in witnesses.items()
                    if row["status"] != "healthy"]
        if replay:
            failures.append("snapshot_replay")
        if len(groups) < MIN_INDEPENDENT:
            failures.append("insufficient_independent_witnesses")
        quality = not replay and all(witnesses[name]["status"] == "healthy"
                                    for name in ("freshness", "consistency"))
        defects = [name for name in VOTERS if quality and witnesses[name]["status"] == "unhealthy"]
        if defects:
            track.opened = True
        fresh_clean = all(row["status"] == "healthy" for row in witnesses.values()) and not replay
        if track.opened and fresh_clean and len(groups) >= MIN_INDEPENDENT:
            track.recent.append(dict(tick=tick, snapshot_sha256=snapshot_sha256,
                                     witnesses_sha256=_digest(witnesses)))
            track.recent = track.recent[-REQUIRED_STREAK:]
        else:
            track.recent.clear()
        masks = tuple(1 << i for i, group in enumerate(groups) for _ in group["voters"])
        native_gate = gate(streak=len(track.recent), required_streak=REQUIRED_STREAK,
                           qualified=track.opened and fresh_clean,
                           witness_masks=masks, min_independent=MIN_INDEPENDENT)
        declared = relapse = False
        track.claim = None
        if track.prior_verification and defects:
            state = "RELAPSE"
            relapse = True
            track.prior_verification = False
        elif not track.opened or not quality:
            state = INDETERMINATE
        elif native_gate["state"] == "VERIFIED":
            state = VERIFIED
            declared = old_claim is None or gap
            track.prior_verification = True
            payload = dict(schema=CONTRACT_SCHEMA, tick=tick, incident_id=incident_id,
                           family=family, snapshot_sha256=snapshot_sha256,
                           model_version=MODEL_VERSION, limit_policy=LIMIT_POLICY,
                           required_channels=list(CHANNELS), min_independent=MIN_INDEPENDENT,
                           independent_count=len(groups), sample_count=REQUIRED_STREAK,
                           unresolved_dependency=False,
                           known_correlated_groups=[g for g in groups if len(g["voters"]) > 1],
                           independence_basis="declared_provenance_not_source_authentication",
                           invalidation_conditions=list(INVALIDATION_CONDITIONS),
                           window=list(track.recent), expires_tick=tick + CLAIM_TTL,
                           statement="simulated_recovery_supported_by_declared_witnesses",
                           execution_authority=False)
            track.claim = dict(payload, sha256=_digest(payload))
        elif fresh_clean:
            if len(groups) < MIN_INDEPENDENT:
                state = "INDEPENDENT_VERIFICATION_PENDING"
            else:
                state = "RECOVERY_CANDIDATE" if len(track.recent) == 1 else "STABILIZING"
        elif "equipment" in defects:
            state = "ACTIVE_FAILURE"
        elif witnesses["equipment"]["status"] == "healthy":
            if defects and witnesses["stability"]["status"] == "healthy":
                state = "DEGRADED_BUT_STABLE"
            else:
                state = "APPARENT_RESTORATION"
        elif defects:
            state = "ACTIVE_FAILURE"
        else:
            state = INDETERMINATE
        track.state = state
        invalidate = old_claim is not None and (track.claim is None or gap)
        expired = old_claim is not None and tick > old_claim["expires_tick"]
        invalidation_reasons = []
        if invalidate:
            invalidation_reasons.extend(failures)
            if gap:
                invalidation_reasons.append("nonconsecutive_samples")
            if expired:
                invalidation_reasons.append("claim_age_exceeded")
            if defects:
                invalidation_reasons.append("fresh_physical_defect")
        return dict(schema=SCHEMA, tick=tick, incident_id=incident_id, family=family,
                    snapshot_sha256=snapshot_sha256, state=state, previous_state=preceding,
                    opened=track.opened, declared=declared, relapse=relapse,
                    verified=track.claim is not None, healthy_streak=len(track.recent),
                    independent_count=native_gate["independent_count"], groups=groups,
                    witnesses=witnesses, failures=failures, defects=defects,
                    abstain=track.claim is None and not defects,
                    expiry_tick=track.claim["expires_tick"] if track.claim else None,
                    expires_tick=track.claim["expires_tick"] if track.claim else None,
                    expired=expired, invalidation_reasons=invalidation_reasons,
                    unresolved_dependency=witnesses["dependents"]["status"] != "healthy",
                    invalidates_contract_sha256=old_claim["sha256"] if invalidate else None,
                    continuity_gap=gap, contract=deepcopy(track.claim), native_gate=native_gate,
                    simulation_only=True, execution_authority=False, unauthorized_effects=0)
