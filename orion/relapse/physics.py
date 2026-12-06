"""Simulation-evaluator physics and episode bookkeeping.

Never give this module's truth stream to candidate diagnostic algorithms.
Legacy evidence is read/reproduced, never reinterpreted or rewritten.
"""
from collections.abc import Mapping
from copy import deepcopy
from hashlib import sha256
import json
import re

from orion.independence import physics as prior

DURATION_SCHEMA = "orion.first-relapse-horizon.duration-reconstruction.v1"
EPISODES_SCHEMA = "orion.first-relapse-horizon.physical-episodes.v1"
PERSISTENT_SCHEMA = "orion.first-relapse-horizon.physical-episode-state.v1"
FAMILIES = prior.FAMILIES
HEALTHY_SECONDS = 21_600
_HORIZON = 6_000_000
_LABEL = re.compile(r"[A-Za-z0-9_.:/-]{1,120}")


def _digest(item):
    return sha256(json.dumps(item, ensure_ascii=True, sort_keys=True,
                             separators=(",", ":")).encode("ascii")).hexdigest()


def _label(value):
    return type(value) is str and _LABEL.fullmatch(value) is not None


def _second(value):
    return type(value) is int and 0 <= value <= _HORIZON


def _project_cells(state, force, start, stop):
    """Reintegrate just the frozen fast stock equations at integer seconds.

    The inherited stocks are held on this input segment between known minute
    edges. This credits only actual unmet service per second, not the full
    length of any endpoint bucket whose aggregate load was unmet.
    """
    available_reserve = state["slow"]["battery"] - state["pending"]
    storage = state["storage"]
    wanted = prior.BASE_LOAD_PER_SECOND + prior.EXTRA_LOAD_PER_SECOND*force.get("fast_load", 0)//1000
    source_cap = prior.FEEDER_PER_SECOND*min(force.get("fast_feeder", 1000),
                                             force.get("power_bus", 1000))//1000
    distribution_cap = prior.DISTRIBUTION_PER_SECOND*force.get("fast_distribution", 1000)//1000
    losses = []
    unmet = imported = served = spill = 0
    for end in range(start+1, stop+1):
        feed = min(source_cap, available_reserve, prior.BUFFER_CAPACITY-storage+wanted)
        available_reserve -= feed
        available = storage+feed
        supplied = min(available, wanted, distribution_cap)
        left = available-supplied
        storage = min(left, prior.BUFFER_CAPACITY)
        imported += feed
        served += supplied
        spill += left-storage
        deficit = wanted-supplied
        if deficit:
            losses.append(end)
            unmet += deficit
    return dict(losses=losses, storage=storage, flows=dict(demand=wanted*(stop-start),
                received=imported, served=served, spilled=spill, unmet=unmet))


def duration_analysis(seconds=7200, seed=369):
    """Independently explain the prior edge-aware endpoint duration overcount."""
    events = prior.seeded_events(seed, seconds)
    old_reference = prior.integrate(seconds, events, resolution=1)
    old_edge = prior.integrate(seconds, events, resolution="edge-aware")
    fine = prior.FastPlant()
    per_second = set()
    for at in range(1, seconds+1):
        if fine.step(at, prior.forcing_at(events, at))["fast_hazard"]:
            per_second.add(at)

    cuts = sorted({0, seconds, *range(60, seconds, 60),
                   *(t for e in events for t in (e.start, e.stop) if 0 < t < seconds)})
    edge = prior.FastPlant()
    reconstructed = set()
    legacy_buckets = set()
    contributions = []
    nonmatching_flows = []
    for start, stop in zip(cuts, cuts[1:]):
        force = prior.forcing_at(events, start+1)
        probe = _project_cells(edge.state, force, start, stop)
        step = edge.step(stop, force, dt=stop-start)
        reconstruct = set(probe["losses"])
        reconstructed.update(reconstruct)
        legacy = set(range(start+1, stop+1)) if step["fast_hazard"] else set()
        legacy_buckets.update(legacy)
        if reconstruct != legacy:
            contributions.append(dict(start=start+1, end_exclusive=stop+1,
                     previously_weighted_seconds=len(legacy), one_second_cell_count=len(reconstruct),
                     extra_old_seconds=sorted(legacy-reconstruct),
                     lost_old_seconds=sorted(reconstruct-legacy),
                     actual_unmet_scaled_energy=probe["flows"]["unmet"],
                     explanation=("buffer initially met the segment's service; only the dry tail was unmet"
                                  if len(legacy) > len(reconstruct) and force.get("fast_feeder", 1000) == 0
                                  else "partial segment loss under discrete stock/service constraints")))
        if probe["flows"] != step["flows"] or probe["storage"] != step["state"]["storage"]:
            nonmatching_flows.append(dict(start=start+1, end_exclusive=stop+1,
                fine_plane=probe["flows"], older_segment=step["flows"],
                fine_storage=probe["storage"], older_segment_storage=step["state"]["storage"]))
    counts = dict(reference=old_reference["fast_hazard_seconds_endpoint_weighted"],
                  legacy_weighted=old_edge["fast_hazard_seconds_endpoint_weighted"],
                  reconstructed=len(reconstructed), direct_fine=len(per_second),
                  replayed_legacy_weighted=len(legacy_buckets))
    return dict(schema=DURATION_SCHEMA, seconds=seconds, seed=seed, counts=counts,
                prior_difference=counts["legacy_weighted"]-counts["reference"],
                corrected_difference=counts["reconstructed"]-counts["reference"],
                same_hazard_seconds=reconstructed == per_second,
                mismatched_second_cells=sorted(reconstructed.symmetric_difference(per_second)),
                exact_legacy_byte_claim=False, legacy_model_unchanged=True,
                comparison_basis="fresh one-second oracle vs constant-forcing edge-segment stock recurrence",
                interval_contributions=contributions, aggregate_flow_disagreements=nonmatching_flows,
                legacy_endpoint_weighting_reproduced=counts["legacy_weighted"] == len(legacy_buckets),
                simulation_only=True, execution_authority=False)


def _fault_map(active_faults):
    if active_faults in (None, ()):
        return {}
    if not isinstance(active_faults, Mapping) or set(active_faults)-set(FAMILIES):
        raise ValueError("invalid evaluator fault mapping")
    result = {}
    for family, labels in active_faults.items():
        if type(labels) is bool:
            labels = (family,) if labels else ()
        elif type(labels) is str:
            labels = (labels,)
        if not isinstance(labels, (tuple, set, frozenset, list)) or len(labels) > 64 or any(
                not _label(x) for x in labels):
            raise ValueError("invalid evaluator fixture labels")
        result[family] = sorted(set(labels))
    return result


class EpisodeTracker:
    """Stable physical episode matching with no inferred operational identity.

    Intervals use the labels of end-of-second samples, [start, end). If a
    coarser interval is admitted, the endpoint state classifies the interval
    and its seconds are marked as endpoint-assumed, not one-second evidence.
    """
    def __init__(self, healthy_seconds=HEALTHY_SECONDS, scope="fixture", *, subsystems=None):
        if not _second(healthy_seconds) or healthy_seconds < 1 or not _label(scope):
            raise ValueError("invalid evaluator identity or healthy threshold")
        if subsystems is not None and (not isinstance(subsystems, Mapping) or
                                       set(subsystems)-set(FAMILIES) or
                                       any(not _label(s) for s in subsystems.values())):
            raise ValueError("invalid subsystem mapping")
        self.scope = scope
        self.healthy_seconds = healthy_seconds
        self._subsystems = dict.fromkeys(FAMILIES)
        self._subsystems.update({family: family for family in FAMILIES} if subsystems is None
                                else {family: subsystems.get(family, family) for family in FAMILIES})
        self._last = 0
        self._healthy = dict.fromkeys(FAMILIES, 0)
        self._active = {}
        self._completed = []
        self._previous = {}
        self._max_dt = 0

    @property
    def active(self):
        return deepcopy(self._active)

    def _episode(self, family, start):
        last = self._previous.get(family)
        key = _digest(dict(schema=EPISODES_SCHEMA, scope=self.scope, family=family,
                           subsystem=self._subsystems[family], start_second=start))
        return dict(id=key, family=family, subsystem=self._subsystems[family], start_second=start,
                    onset_second=start, end_second=None, observed_end_exclusive=start, censored=True,
                    continuous_seconds=0, duration_seconds=0,
                    recurrence_of=last, prior_healthy_seconds=self._healthy[family],
                    recurrence_after_healthy=last is not None and self._healthy[family] >= self.healthy_seconds,
                    active_fault_seconds=0, seen_faults=[], consequence_seconds=0,
                    endpoint_assumed_seconds=0, overlapping_episode_ids=[])

    def step(self, end_second, signals, *, dt=1, active_faults=()):
        if not _second(end_second) or type(dt) is not int or not 1 <= dt <= 60 or end_second != self._last+dt:
            raise ValueError("nonconsecutive physical episode evaluation")
        if (not isinstance(signals, Mapping) or set(signals) != set(FAMILIES) or any(
                type(v) is not int or not 0 <= v <= 10_000 for v in signals.values())):
            raise ValueError("required physical family signals missing or invalid")
        annotations = _fault_map(active_faults)
        first = self._last+1
        opened, closed, now = [], [], {}
        for family in FAMILIES:
            if signals[family] >= 100:
                if family not in self._active:
                    self._active[family] = self._episode(family, first)
                    opened.append(self._active[family]["id"])
                row = self._active[family]
                self._healthy[family] = 0
                d = end_second+1-row["start_second"]
                row.update(observed_end_exclusive=end_second+1, continuous_seconds=d, duration_seconds=d)
                if dt > 1:
                    row["endpoint_assumed_seconds"] += dt
                labels = annotations.get(family, [])
                if labels:
                    row["seen_faults"] = sorted(set(row["seen_faults"]).union(labels))
                    row["active_fault_seconds"] += dt
                elif row["seen_faults"]:
                    row["consequence_seconds"] += dt
                now[family] = row["id"]
            else:
                previous = self._active.pop(family, None)
                if previous is not None:
                    previous.update(end_second=first, censored=False)
                    self._previous[family] = previous["id"]
                    self._completed.append(previous)
                    closed.append(deepcopy(previous))
                self._healthy[family] += dt
        for family, key in now.items():
            row = self._active[family]
            overlap = row["overlapping_episode_ids"]
            for peer in now.values():
                if peer != key and peer not in overlap:
                    overlap.append(peer)
            overlap.sort()
        self._last = end_second
        self._max_dt = max(self._max_dt, dt)
        return dict(opened=opened, closed=closed, active=self.active)

    def finish(self, end_second=None):
        if end_second is not None and end_second != self._last:
            raise ValueError("cannot extend physical truth without observations")
        episodes = sorted(deepcopy(self._completed)+list(self.active.values()),
                          key=lambda row: (row["start_second"], row["family"], row["id"]))
        return dict(schema=EPISODES_SCHEMA, scope=self.scope, last_second=self._last,
                    maximum_interval_seconds=self._max_dt, healthy_seconds=self.healthy_seconds,
                    duration_basis="integer end-of-second labels, [start,end); censored endpoint retained separately",
                    consequence_basis="adjacency to an earlier same-episode annotated fault, not proven causality",
                    episodes=episodes, evaluator_only=True, execution_authority=False)

    def persistent(self):
        body = dict(schema=PERSISTENT_SCHEMA, scope=self.scope, healthy_seconds=self.healthy_seconds,
                    subsystems=dict(self._subsystems), last_second=self._last, max_dt=self._max_dt,
                    healthy=dict(self._healthy), active=self.active, completed=deepcopy(self._completed),
                    previous=dict(self._previous))
        return dict(body, sha256=_digest(body))

    @classmethod
    def restore(cls, snapshot):
        try:
            body = {k: v for k, v in snapshot.items() if k != "sha256"}
            expected = set(cls().persistent())-{"sha256"}
            if set(body) != expected or body["schema"] != PERSISTENT_SCHEMA or snapshot["sha256"] != _digest(body):
                raise ValueError("malformed or damaged episode checkpoint")
            result = cls(body["healthy_seconds"], body["scope"], subsystems=body["subsystems"])
            last = body["last_second"]
            if not _second(last) or not _second(body["max_dt"]) or not 0 <= body["max_dt"] <= min(60, last):
                raise ValueError("episode checkpoint clock mismatch")
            healthy, active, completed, previous = (body[name] for name in ("healthy", "active", "completed", "previous"))
            if (type(healthy) is not dict or set(healthy) != set(FAMILIES) or any(
                    not _second(v) or v > last for v in healthy.values()) or type(active) is not dict or
                    set(active)-set(FAMILIES) or type(previous) is not dict or
                    set(previous)-set(FAMILIES) or type(completed) is not list):
                raise ValueError("invalid episode checkpoint family records")
            seen = {}
            all_ids = set()
            rows = completed+list(active.values())
            keys = set(result._episode(FAMILIES[0], 1))
            for row in sorted(rows, key=lambda r: r["start_second"]):
                if set(row) != keys or row["family"] not in FAMILIES:
                    raise ValueError("invalid physical episode row")
                family, begin, end, through = (row[n] for n in ("family", "start_second", "end_second",
                                                               "observed_end_exclusive"))
                canonical_id = result._episode(family, begin)["id"]
                length = through-begin
                was = seen.get(family)
                prior_healthy = begin-(was["end_second"] if was else 1)
                count_keys = ("duration_seconds", "continuous_seconds", "prior_healthy_seconds",
                              "active_fault_seconds", "consequence_seconds", "endpoint_assumed_seconds")
                labels = row["seen_faults"]
                if (any(not _second(row[k]) for k in count_keys)
                        or type(labels) is not list or any(not _label(v) for v in labels)
                        or labels != sorted(set(labels)) or bool(labels) != bool(row["active_fault_seconds"])
                        or (row["consequence_seconds"] and not labels)):
                    raise ValueError("invalid physical evidence counters")
                if (row["id"] != canonical_id or row["id"] in all_ids or
                        row["subsystem"] != result._subsystems[family] or
                        not 1 <= begin < through <= last+1 or row["onset_second"] != begin or
                        row["duration_seconds"] != length or row["continuous_seconds"] != length or
                        row["recurrence_of"] != (was["id"] if was else None) or prior_healthy < 0 or
                        row["prior_healthy_seconds"] != prior_healthy or
                        row["recurrence_after_healthy"] is not (was is not None and prior_healthy >= result.healthy_seconds) or
                        not 0 <= row["endpoint_assumed_seconds"] <= length or
                        not 0 <= row["active_fault_seconds"]+row["consequence_seconds"] <= length):
                    raise ValueError("invalid physical episode semantics")
                if end is None:
                    if active.get(family) != row or through != last+1 or row["censored"] is not True:
                        raise ValueError("invalid censored physical episode")
                else:
                    if through != end or end > last or row["censored"] is not False:
                        raise ValueError("invalid closed physical episode")
                    seen[family] = row
                all_ids.add(row["id"])
            overlap_expected = {row["id"]: set() for row in rows}
            running = []
            for row in sorted(rows, key=lambda value: (value["start_second"], value["family"])):
                running = [peer for peer in running if peer["observed_end_exclusive"] > row["start_second"]]
                for peer in running:
                    if peer["family"] == row["family"]:
                        raise ValueError("overlapping same-family episode identities")
                    overlap_expected[row["id"]].add(peer["id"])
                    overlap_expected[peer["id"]].add(row["id"])
                running.append(row)
            if any(row["overlapping_episode_ids"] != sorted(overlap_expected[row["id"]]) for row in rows):
                raise ValueError("invalid overlap references")
            if previous != {family: record["id"] for family, record in seen.items()} or any(
                    healthy[family] != (0 if family in active else last+1-seen[family]["end_second"]
                                        if family in seen else last) for family in FAMILIES):
                raise ValueError("invalid physical episode checkpoint counters")
            result._last, result._max_dt = last, body["max_dt"]
            result._healthy, result._active, result._completed, result._previous = deepcopy(
                (healthy, active, completed, previous))
            return result
        except (TypeError, KeyError, AttributeError) as exc:
            raise ValueError("invalid episode checkpoint fields") from exc
