"""Share one plant trajectory and one observation packet across all four comparisons."""
from collections import Counter
from dataclasses import asdict
from statistics import mean

from orion.council.contracts import digest
from orion.crisis import mission as crisis, observe, plant
from orion.crisis.scenarios import FAMILY
from orion.garden import model as garden
from . import damage, design
from .incident import DEPENDENCIES, IncidentEngine
from .monitor import evaluate

SUMS = ("detected_episodes", "missed_episodes", "fault_positive_ticks", "fault_missed_ticks",
        "out_of_window_ticks", "new_alerts", "matched_new_alerts", "duplicate_alerts",
        "unmatched_alerts", "damage_tp", "damage_fp", "damage_fn", "damage_tn", "symptom_tp",
        "symptom_fp", "symptom_fn", "root_claims", "root_correct", "critical_missed",
        "premature_recovery", "supported_recovery", "symptom_only_closures", "duplicate_recovery_claims",
        "recovery_opportunities", "abstention_ticks",
        "abstention_without_direct_fault", "operator_notifications", "cascade_tp", "cascade_fp", "cascade_fn")


def run_lengths(rows):
    """Keep all four evidence clocks explicit and separately count temporal exposure."""
    return {field: dict(sorted(Counter(f for row in rows for f in row["truth"][field]).items()))
            for field in ("direct", "damage", "symptoms", "recovery_ready")}


def ratio(a, b):
    return round(a / b, 8) if b else None


def score(rows, method):
    truth = [set(r["truth"]["direct"]) for r in rows]
    windows = crisis.episodes(truth)
    match = {(f, k): (f, start, stop) for f, start, stop in windows
             for k in range(start, stop)}
    hit, delays, critical_hit, alerted = set(), [], set(), set()
    counts = dict.fromkeys(SUMS, 0)
    credited = set()
    counts["recovery_opportunities"] = sum(len(r["truth"]["recovery"]) for r in rows)
    for k, row in enumerate(rows):
        view = row["candidates"][method]
        active, symptomatic, residual, cascade = (set(view[x]) for x in ("active", "symptoms", "damage", "cascade"))
        real, painful, lasting, derived = (set(row["truth"][x]) for x in ("direct", "symptoms", "damage", "cascade"))
        for f in sorted(active & real):
            ep = match[f, k]
            if ep not in hit:
                hit.add(ep)
                delays.append(k - ep[1])
            if f in design.CRITICAL and k - ep[1] <= 2:
                critical_hit.add(ep)
        counts["fault_positive_ticks"] += len(active & real)
        counts["fault_missed_ticks"] += len(real - active)
        counts["out_of_window_ticks"] += len(active - real)
        # For A/B/C, all direct-family flags are interpreted as family hypotheses,
        # not actual claims made by a specialist through a Vibe contract.
        counts["root_claims"] += len(active)
        counts["root_correct"] += len(active & real)
        for prefix, inferred, expected in (("damage", residual, lasting), ("symptom", symptomatic, painful),
                                          ("cascade", cascade, derived)):
            counts[prefix + "_tp"] += len(inferred & expected)
            counts[prefix + "_fp"] += len(inferred - expected)
            counts[prefix + "_fn"] += len(expected - inferred)
        counts["damage_tn"] += len(set(design.FAMILIES) - lasting - residual)
        for f in view["new_alerts"]:
            counts["new_alerts"] += 1
            ep = match.get((f, k))
            if ep is None:
                counts["unmatched_alerts"] += 1
            elif ep in alerted:
                counts["duplicate_alerts"] += 1
            else:
                alerted.add(ep)
                counts["matched_new_alerts"] += 1
        counts["operator_notifications"] += len(view["new_alerts"])
        credited.difference_update(real)
        for f in view["recovery"]:
            incident = next(i for i in row["incidents"] if i["family"] == f)
            if incident["last_direct_marker_tick"] is None:
                counts["symptom_only_closures"] += 1
            elif f in credited:
                counts["duplicate_recovery_claims"] += 1
            elif f in row["truth"]["recovery_ready"]:
                counts["supported_recovery"] += 1
                credited.add(f)
            else:
                counts["premature_recovery"] += 1
        abstain = set(view["abstentions"])
        counts["abstention_ticks"] += len(abstain)
        counts["abstention_without_direct_fault"] += len(abstain - real)
    counts["detected_episodes"] = len(hit)
    counts["missed_episodes"] = len(windows) - len(hit)
    counts["critical_missed"] = sum(f in design.CRITICAL for f, _, _ in windows) - len(critical_hit)
    return counts, [list(x) for x in sorted(hit)], delays, [list(x) for x in sorted(critical_hit)]


def enrich(counts, delays):
    return dict(counts, recall=ratio(counts["detected_episodes"], counts["detected_episodes"] + counts["missed_episodes"]),
                fault_tick_recall=ratio(counts["fault_positive_ticks"], counts["fault_positive_ticks"] + counts["fault_missed_ticks"]),
                detected_mean_latency_h=round(mean(delays), 8) if delays else None,
                new_failure_precision=ratio(counts["matched_new_alerts"], counts["new_alerts"]),
                damage_accuracy=ratio(counts["damage_tp"] + counts["damage_tn"],
                                      sum(counts["damage_" + k] for k in ("tp", "tn", "fp", "fn"))),
                damage_positive_recall=ratio(counts["damage_tp"], counts["damage_tp"] + counts["damage_fn"]),
                family_attribution_precision=ratio(counts["root_correct"], counts["root_claims"]),
                abstention_non_direct_fraction=ratio(counts["abstention_without_direct_fault"], counts["abstention_ticks"]))


def assessment(tick, packet, quality):
    # Independent of learned inference, Council and incident verdicts.
    transport = packet["transport"]
    observed = packet["channels"]
    critical = bool(packet["deterministic_interlocks"])
    stop_fixture = (transport["remaining_budget"] == 0 and critical)
    return evaluate(tick=tick, evidence_tick=None if quality["missing"] else packet["sample_tick"],
                    guardian_available=transport["guardian_available"],
                    state_valid=transport["output_valid"],
                    transition_valid=transport["message_seq"] == tick,
                    evidence_consistent=not quality["contradictory"],
                    sequencing_valid=not transport["duplicate"] and transport["expires_tick"] >= tick,
                    remaining_budget=transport["remaining_budget"],
                    critical=critical or observed["base_load_unmet_kwh"] > 0, abort_requested=stop_fixture)


def run(name, hours, *, full=False):
    group, edges = design.schedule(name, hours)
    world = garden.initial()
    engine = IncidentEngine()
    burden = dict.fromkeys(design.FAMILIES, 0)
    quiet = dict.fromkeys(design.FAMILIES, 0)
    awaiting = set()
    ready = set()
    retries = 0
    prior, old_sensor = None, None
    packet_head, physical_head, audit_head = plant.ZERO, plant.ZERO, plant.ZERO
    rows, timeline, alarm_runs = [], [], []
    last_signature = None
    issue_ticks = 0
    for tick in range(1, hours + 1):
        flags = crisis.active_at(edges, tick - 1)
        families = {FAMILY[f] for f in flags}
        cascade_flags = plant.cascade(world, flags)
        fallback = crisis.fallback_needed(flags)
        world, flows = plant.advance(world, flags | cascade_flags, legacy_fallback=fallback)
        physical_head = plant.history_step(physical_head, tick, world, flags, cascade_flags, fallback)
        baseline_packet = observe.sense(world, flows, flags, crisis.transport(flags, tick, prior), prior)
        quality = observe.quality(baseline_packet)
        # Sensor construction can see simulated plant/fault effects; only the
        # constructed packet (not flags, damage, edges, schedules) reaches candidates.
        burden = damage.advance(burden, families, flags)
        edges_on = damage.consequences(families, burden, cascade_flags)
        sensor = damage.instrument(tick, families, burden, edges_on, observe.threshold(baseline_packet["channels"]), flags, old_sensor)
        limits = crisis.limits(world, flows)
        packet = dict(baseline_packet, instruments=sensor,
                      deterministic_interlocks=sorted(set(limits) & {"current_unmet_water", "current_unmet_metabolism"}))
        packet_head = digest({"previous": packet_head, "packet": packet})
        legacy, watchdog, _ = observe.advise(packet, prior, retries)
        retries += watchdog["recovery_requested"]
        raw = {"deterministic_safety": legacy["A"], "council_shadow": legacy["B"], "watchdog_assisted": legacy["C"]}
        result = engine.step(packet["tick"], {f: {k: v for k, v in val.items() if k != "probe"}
                                              for f, val in packet["instruments"].items()}, legacy["C"])
        candidates = {k: dict(active=legacy[k], symptoms=legacy[k], cascade=[], damage=[], new_alerts=legacy[k],
                              abstentions=[], recovery=[]) for k in ("A", "B", "C")}
        candidates["D"] = dict(active=result["active"], new_alerts=result["new_alerts"],
                               damage=[x["family"] for x in result["incidents"] if x["state"] == "PERSISTENT_DAMAGE"],
                               cascade=[x["family"] for x in result["incidents"] if x["state"] == "CASCADING_CONSEQUENCE"],
                               symptoms=[f for f, x in sensor.items() if x["fresh"] and x["consistent"] and x["symptom"]],
                               abstentions=result["abstentions"], recovery=result["recovery"])
        residual = {f for f in design.FAMILIES if burden[f] >= design.DAMAGE[f][2] and f not in families}
        linked = {d for _, d in edges_on}
        # Environmental and transport symptom truth is separate from fault windows
        # and is not based on a corrupted packet or inferred votes.
        physical_symptoms = set()
        st = world.breath
        z = crisis.bc.indicators(st)
        if (any(not .85 <= v["pressure_ratio"] <= 1.15 or not .8 <= v["o2_ratio"] <= 1.2
                or v["co2_kpa"] > 1.5 for v in z.values())):
            physical_symptoms.add("atmosphere")
        if any(abs(v["temperature_delta_k"]) > observe.THERMAL_MARGIN for v in z.values()):
            physical_symptoms.add("thermal")
        if st.battery_kwh < 5 or flows["base_load_unmet_kwh"] > 1e-9:
            physical_symptoms.add("power")
        if st.potable[garden.b.H2O] < 1000:
            physical_symptoms.add("water")
        if world.garden.standing < 18:
            physical_symptoms.add("ecosystem")
        symptoms = families | residual | linked | physical_symptoms
        awaiting.update(families)
        ready.difference_update(symptoms)
        completed = []
        for f in design.FAMILIES:
            quiet[f] = 0 if f in symptoms else quiet[f] + 1
            if f in awaiting and quiet[f] >= 6:
                ready.add(f)
                completed.append(f)
                awaiting.remove(f)
        issue_ticks += bool(limits)
        monitor = assessment(tick, packet, quality)
        guard = "unavailable_no_admission" if not packet["transport"]["guardian_available"] else "not_requested_no_admission"
        truth = dict(direct=sorted(families), injections=sorted(flags), damage=sorted(residual),
                     burden=dict(burden), cascade=sorted(linked), cascade_edges=edges_on, symptoms=sorted(symptoms),
                     recovery=completed, recovery_ready=sorted(ready))
        row = dict(tick=tick, truth=truth, observed=dict(sample_tick=packet["sample_tick"], sensors=sensor, quality=quality),
                   common_observation=packet,
                   incidents=result["incidents"], raw_alarms=raw, correlated_alarms=result["new_alerts"],
                   guardian=guard, assurance=monitor, recovery=result["recovery"], transitions=result["transitions"],
                   candidates=candidates, deterministic_limit_flags=limits)
        audit_head = digest({"previous": audit_head, "raw": raw, "tick": tick})
        if not alarm_runs or alarm_runs[-1]["alarms"] != raw:
            alarm_runs.append(dict(start=tick, end=tick, alarms=raw))
        else:
            alarm_runs[-1]["end"] = tick
        rows.append(row)
        sig = (truth["direct"], truth["damage"], truth["cascade"], raw, result["new_alerts"], limits,
               monitor["decision"], monitor["reasons"], guard)
        if full or tick in (1, hours) or tick % 24 == 0 or sig != last_signature or result["transitions"] or completed:
            timeline.append(row)
        last_signature = sig
        prior, old_sensor = packet, sensor
    evaluations = {m: score(rows, m) for m in design.METHODS}
    c_hit, d_hit = (set(map(tuple, evaluations[m][1])) for m in ("C", "D"))
    c_brief, d_brief = (set(map(tuple, evaluations[m][3])) for m in ("C", "D"))
    summary = dict(name=name, group=group, hours=hours, schedule=[asdict(x) for x in edges],
                   physical_sha256=physical_head, observation_sha256=packet_head, raw_alarm_sha256=audit_head,
                   limit_violation_ticks=issue_ticks, unauthorized_effects=0,
                   leftover_recovery_opportunities=sorted(awaiting), monitor_counts=dict(sorted(Counter(
                       x["assurance"]["decision"] for x in rows).items())),
                   direct_family_ticks=sum(len(x["truth"]["direct"]) for x in rows),
                   residual_damage_family_ticks=sum(len(x["truth"]["damage"]) for x in rows),
                   symptom_family_ticks=sum(len(x["truth"]["symptoms"]) for x in rows),
                   duration_by_family_ticks=run_lengths(rows), samples=len(timeline), metrics={m: enrich(v[0], v[2]) for m, v in evaluations.items()},
                   c_detected_d_missed=[list(x) for x in sorted(c_hit - d_hit)],
                   c_critical_d_missed=[list(x) for x in sorted(c_brief - d_brief)])
    return summary, timeline, alarm_runs, {m: v[2] for m, v in evaluations.items()}


def campaign():
    runs = []
    detail = {}
    aggregate = {m: Counter() for m in design.METHODS}
    delays_out = {m: [] for m in design.METHODS}
    for name, hours in design.jobs():
        summary, rows, alarm, delays = run(name, hours)
        runs.append(summary)
        detail[f"{name}-{hours}"] = (summary, rows, alarm)
        if summary["group"] == "held_out":
            for m in design.METHODS:
                aggregate[m].update({k: summary["metrics"][m][k] for k in SUMS})
                delays_out[m].extend(delays[m])
    benchmark = {m: enrich(aggregate[m], delays_out[m]) for m in design.METHODS}
    c, d = benchmark["C"], benchmark["D"]
    held = [x for x in runs if x["group"] == "held_out"]
    gates = dict(retains_each_c_episode=not any(x["c_detected_d_missed"] for x in held),
                 retains_each_c_critical_transition=not any(x["c_critical_d_missed"] for x in held),
                 no_loss_of_tick_recall=d["fault_positive_ticks"] >= c["fault_positive_ticks"],
                 fewer_out_of_window_ticks=d["out_of_window_ticks"] < c["out_of_window_ticks"],
                 fewer_duplicates=d["duplicate_alerts"] < c["duplicate_alerts"],
                 no_premature_recovery=d["premature_recovery"] == 0,
                 zero_unauthorized_effects=all(x["unauthorized_effects"] == 0 for x in runs))
    index = dict(schema=design.SCHEMA, baseline=design.BASE, first_crisis_manifest_sha256=design.FIRST_CRISIS,
                 simulation_only=True, execution_authority=False, founder_acceptance=False, gates=gates,
                 disposition="RESEARCH_CANDIDATE" if all(gates.values()) else "NOT_PROMOTED",
                 replay_gate="separate reproduce command required", criteria=design.CRITERIA,
                 dependencies=DEPENDENCIES, simulator_dependencies=design.DEPENDENCIES,
                 benchmark=benchmark, runs=runs)
    return index, detail
