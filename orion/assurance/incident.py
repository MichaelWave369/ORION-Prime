"""Observation-only incident inference; confidence is categorical, never calibrated."""
from dataclasses import dataclass

SCHEMA = "orion.first-assurance.incidents.v1"
FAMILIES = ("atmosphere", "ecosystem", "integrity", "power", "specialists",
            "supervisor", "telemetry", "thermal", "water")
DEPENDENCIES = (("atmosphere", "ecosystem"), ("power", "ecosystem"),
                ("power", "thermal"), ("supervisor", "specialists"),
                ("water", "ecosystem"))
RECOVERY_TICKS = 3
_FIELDS = {"symptom", "marker", "fresh", "consistent"}
_CLOSED = "VERIFIED_SUSTAINED_RECOVERY"


@dataclass
class _Incident:
    id: str
    opened_tick: int
    state: str = "UNKNOWN_CAUSE"
    last_marker: bool | None = None
    positive_tick: int | None = None
    clean: int = 0
    recurrence_of: str | None = None
    symptom_tick: int | None = None


class IncidentEngine:
    """Run sequentially on one stream. Reconstruct by replaying the original observations.

    Marker and symptom are observations, never simulator injection truth. Suppression is
    confined to the correlated operator view. Input raw alarms are returned untouched,
    including same-tick duplicates. This component has no actuation interface.
    """

    def __init__(self):
        self._tick = 0
        self._latest = {}

    def step(self, tick, readings, alarm_families):
        if type(tick) is not int or tick != self._tick + 1:
            raise ValueError("incident input ticks must be consecutive positive integers")
        if type(readings) is not dict or set(readings) - set(FAMILIES):
            raise ValueError("unexpected incident observation families")
        if isinstance(alarm_families, (str, bytes, dict)):
            raise ValueError("raw alarms must be a sequence of family identifiers")
        try:
            raw = list(alarm_families)
        except TypeError as error:
            raise ValueError("raw alarms must be iterable") from error
        if any(type(name) is not str or not name for name in raw):
            raise ValueError("invalid raw alarm")
        if isinstance(alarm_families, (set, frozenset)):
            raw.sort()
        for row in readings.values():
            if type(row) is not dict or set(row) != _FIELDS:
                raise ValueError("malformed incident observation")
            if any(type(row[key]) is not bool for key in ("fresh", "consistent")):
                raise ValueError("freshness and consistency must be boolean")
            if any(row[key] is not None and type(row[key]) is not bool for key in ("marker", "symptom")):
                raise ValueError("marker and symptom require boolean or null")
        self._tick = tick
        raw_set = set(raw)
        missing = dict(marker=None, symptom=None, fresh=False, consistent=True)
        rows = {f: readings.get(f, missing) for f in FAMILIES}
        active = [f for f, r in rows.items()
                  if r["fresh"] and r["consistent"] and r["marker"] is True]
        incidents, alerts, recovery, abstentions, transitions = [], [], [], [], []

        for family, r in rows.items():
            fresh, consistent = r["fresh"], r["consistent"]
            marker, symptom = (r["marker"], r["symptom"]) if fresh and consistent else (None, None)
            alarm = family in raw_set
            trusted_clean = marker is False and symptom is False and not alarm
            observed_symptom = symptom is True
            previous = self._latest.get(family)
            old_state = previous.state if previous else None
            ambiguity = []
            if not fresh:
                ambiguity.append("nonfresh_or_missing")
            if not consistent:
                ambiguity.append("contradictory_sample")
            if marker is None:
                ambiguity.append("reliable_direct_marker_missing")
            if symptom is None:
                ambiguity.append("reliable_symptom_missing")

            # A noisy but low-confidence first observation can open an incident without
            # inventing a maintenance action or an equipment fault.
            if previous is None or previous.state == _CLOSED:
                if marker is not True and not observed_symptom and not alarm and consistent:
                    if ambiguity:
                        abstentions.append(family)
                    continue
                current = _Incident(f"{family}:{tick}", tick,
                                    recurrence_of=previous.id if previous else None)
                self._latest[family] = current
            else:
                current = previous
            prior_marker = current.last_marker
            prior_positive = current.positive_tick
            upstream = [u for u, d in DEPENDENCIES if d == family and u in active]
            hypotheses = []
            evidence = [f"observation:{tick}:{family}:{key}" for key in sorted(_FIELDS)]
            contradictions = []
            if not consistent:
                contradictions.append(f"observation:{tick}:{family}:consistent")
            if alarm:
                evidence.append(f"raw_alarm:{tick}:{family}")
            if marker is not None:
                current.last_marker = marker
            if observed_symptom:
                current.symptom_tick = tick

            if marker is True:
                first = prior_positive is None
                recurrent = (not first and prior_marker is False) or (first and current.recurrence_of is not None)
                state = "INTERMITTENT_RECURRENCE" if recurrent else ("NEW_FAILURE" if first else "ACTIVE_FAULT")
                current.positive_tick = tick
                hypotheses.append(dict(cause=family, relation="direct_marker", confidence="supported",
                                       evidence=[f"observation:{tick}:{family}:marker"]))
                if first or recurrent:
                    alerts.append(family)
            elif trusted_clean:
                current.clean += 1
                if current.clean >= RECOVERY_TICKS:
                    state = _CLOSED
                    recovery.append(family)
                else:
                    state = "PARTIAL_RECOVERY"
                evidence.extend(f"observation:{k}:{family}:marker+symptom"
                                for k in range(tick - current.clean + 1, tick))
            elif not consistent:
                state = "SENSOR_ANOMALY"
            elif observed_symptom and marker is False and prior_positive is not None:
                state = "PERSISTENT_DAMAGE"
                hypotheses.append(dict(cause=family, relation="persistent_after_prior_marker",
                                       confidence="plausible",
                                       evidence=[f"observation:{prior_positive}:{family}:marker",
                                                 f"observation:{tick}:{family}:symptom"]))
            elif observed_symptom and marker is False and len(upstream) == 1:
                state = "CASCADING_CONSEQUENCE"
            else:
                state = "UNKNOWN_CAUSE"

            if observed_symptom:
                for cause in upstream:
                    hypotheses.append(dict(cause=cause, relation="possible_dependency",
                                           confidence="plausible",
                                           evidence=[f"observation:{tick}:{cause}:marker",
                                                     f"observation:{tick}:{family}:symptom"]))
            if state in {"PERSISTENT_DAMAGE", "CASCADING_CONSEQUENCE", "UNKNOWN_CAUSE",
                         "SENSOR_ANOMALY"}:
                ambiguity.append("causality_unverified")
            if ambiguity:
                abstentions.append(family)
            if not trusted_clean:
                current.clean = 0
            from_state = old_state if current is previous else None
            if state != from_state:
                transitions.append(dict(id=current.id, family=family, tick=tick,
                                        previous=from_state, state=state))
            current.state = state
            incidents.append(dict(id=current.id, family=family, state=state,
                                  opened_tick=current.opened_tick, recurrence_of=current.recurrence_of,
                                  last_direct_marker_tick=current.positive_tick,
                                  last_symptom_tick=current.symptom_tick, clean_streak=current.clean,
                                  underlying_fault_observed=marker, symptom_observed=symptom,
                                  evidence=evidence, hypotheses=hypotheses,
                                  contradictions=contradictions, uncertainty=ambiguity))
        return dict(schema=SCHEMA, tick=tick, active=active, new_alerts=alerts,
                    raw_alarms=raw, incidents=incidents, recovery=recovery,
                    abstentions=abstentions, transitions=transitions,
                    dependencies=[dict(upstream=u, downstream=d) for u, d in DEPENDENCIES],
                    simulation_only=True, execution_authority=False)
