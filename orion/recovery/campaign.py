"""Fresh recovery campaign over the inherited simulation. Uses no external interfaces."""
from collections import Counter
from dataclasses import asdict
from math import ceil
from statistics import mean

from orion.assurance.incident import IncidentEngine
from orion.assurance.campaign import assessment
from orion.council.contracts import canonical, digest
from orion.crisis import mission, observe, plant
from orion.crisis.scenarios import FAMILY
from orion.garden import model as garden
from . import design as d, witnesses as w
from .verify import Engine

CHAINS = ("physical", "incident", "alarms", "recovery", "packet")
MODES = ("standard", "no_direct_marker")


def _legacy_readings(frames):
    return {f: dict(marker=not r["equipment"]["value"] if r["equipment"]["value"] is not None else None,
                    symptom=not r["environment"]["value"] if r["environment"]["value"] is not None else None,
                    fresh=bool(r["freshness"]["value"]),
                    consistent=bool(r["consistency"]["value"])) for f, r in frames.items()}


def stream(name, hours):
    group, events, attacks = d.schedule(name, hours)
    world = garden.initial()
    burden = dict(w.NORMAL)
    response = dict.fromkeys(d.SUBSYSTEMS, 93)
    healthy = dict.fromkeys(d.SUBSYSTEMS, 0)
    started = set()
    ready = set()
    prev_packet, prev_frames, retries = None, {}, 0
    heads = dict.fromkeys(CHAINS, plant.ZERO)
    pipes = {m: (Engine(), IncidentEngine(), {f: [[False, 0, False], [False, 0, False]]
                                             for f in d.SUBSYSTEMS}, {}) for m in MODES}
    for t in range(1, hours + 1):
        direct = frozenset(e.name for e in events if e.active(t))
        attack = frozenset(e.name for e in attacks if e.active(t))
        effects = {FAMILY[x] for x in direct}
        cascades = plant.cascade(world, direct)
        legacy = mission.fallback_needed(direct)
        world, flows = plant.advance(world, direct | cascades, legacy_fallback=legacy)
        burden = w.burdens(burden, effects, cascades)
        transport_flags = {"guardian_outage"} if "guardian_loss" in attack or "shared_comms" in attack else set()
        if "repeated" in attack:
            transport_flags.add("duplicate")
        if "fabricated" in attack:
            transport_flags.add("state_corruption")
        transport = mission.transport(transport_flags, t, prev_packet)
        ideal = observe.sense(world, flows, set(), transport, None)
        packet = observe.sense(world, flows, {w.ATTACK_QUALITY[k] for k in attack if k in w.ATTACK_QUALITY},
                               transport, prev_packet)
        physical = w.measured_functions(world, flows, ideal, burden, effects, cascades)
        for f in d.SUBSYSTEMS:
            target = 24 if f in effects else (73 if not physical[f]["dependents"] else 91)
            response[f] = (response[f] + 3 * target) // 4
        frames = {f: w.frame_for(t, f, physical[f], attack, transport["guardian_available"],
                                 prev_frames.get(f), response[f]) for f in d.SUBSYSTEMS}
        limits = mission.limits(world, flows)
        packet.update(witnesses=frames, deterministic_interlocks=sorted(
            set(limits) & {"current_unmet_water", "current_unmet_metabolism"}))
        observed_quality = observe.quality(packet)
        decisions, watchdog, _ = observe.advise(packet, prev_packet, retries)
        retries += watchdog["recovery_requested"]
        monitoring = assessment(t, packet, observed_quality)
        guardian = "available_no_admission" if transport["guardian_available"] else "unavailable_no_admission"
        raw = dict(threshold=decisions["A"], council=decisions["B"], watchdog=decisions["C"])
        candidate_sets, incident_rows = {}, {}
        for mode, (engine, causal, old, watch) in pipes.items():
            fset = frames if mode == "standard" else {f: w.ablate(frame) for f, frame in frames.items()}
            shared_projection = dict(packet, witnesses=fset)
            snap = digest(shared_projection)
            historic = causal.step(t, _legacy_readings(fset), decisions["C"])
            methods = {m: dict(declared=[], relapse=[], abstained=[], verified=[], independent=[])
                       for m in d.METHODS}
            direct_rows = []
            for family in d.SUBSYSTEMS:
                family_id = f"{name}:{family}"
                row = engine.step(t, family_id, family, fset[family], snap)
                direct_rows.append(row)
                for m, baseline, n, status in (("A", "A", 1, old[family][0]), ("B", "C", 3, old[family][1])):
                    if family in decisions[baseline]:
                        if status[2]:
                            methods[m]["relapse"].append(family)
                        status[:] = [True, 0, False]
                    elif status[0]:
                        if observed_quality["stale"] or (m == "B" and not transport["guardian_available"]):
                            status[1] = 0
                            methods[m]["abstained"].append(family)
                        else:
                            status[1] += 1
                        if status[1] == n:
                            methods[m]["declared"].append(family)
                            status[0] = False
                            status[2] = True
                    if status[2]:
                        methods[m]["verified"].append(family)
                for m in ("D", "E"):
                    if row["declared"]:
                        methods[m]["declared"].append(family)
                    if row["verified"]:
                        methods[m]["verified"].append(family)
                    if row["abstain"] and row["opened"]:
                        methods[m]["abstained"].append(family)
                    methods[m]["independent"].append(row["independent_count"])
                # E follows previously verified incidents after the claim is revoked.
                # Two consecutive fresh physically unhealthy observations corroborate
                # across ticks, without treating a sensor ambiguity as relapse.
                awaiting, streak = watch.get(family, (False, 0))
                if row["declared"]:
                    awaiting, streak = True, 0
                elif awaiting and row["defects"]:
                    streak += 1
                    if streak >= 2:
                        methods["E"]["relapse"].append(family)
                        awaiting, streak = False, 0
                else:
                    streak = 0
                watch[family] = (awaiting, streak)
            methods["C"].update(declared=[f for f in historic["recovery"] if f in d.SUBSYSTEMS],
                                relapse=[r["family"] for r in historic["transitions"] if r["state"] == "INTERMITTENT_RECURRENCE" and r["family"] in d.SUBSYSTEMS],
                                abstained=[f for f in historic["abstentions"] if f in d.SUBSYSTEMS],
                                verified=[r["family"] for r in historic["incidents"]
                                          if r["state"] == "VERIFIED_SUSTAINED_RECOVERY" and r["family"] in d.SUBSYSTEMS])
            candidate_sets[mode] = methods
            incident_rows[mode] = direct_rows
        bad = {f for f in d.SUBSYSTEMS if not all(physical[f].values())}
        started.update(bad)
        relapsed = ready & bad
        ready.difference_update(bad)
        new_ready = []
        for f in d.SUBSYSTEMS:
            healthy[f] = 0 if f in bad else healthy[f] + 1
            if f in started and f not in ready and healthy[f] == d.WINDOW:
                ready.add(f)
                new_ready.append(f)
        truth = dict(injections=sorted(direct), hazards=sorted(bad), direct=sorted(effects),
                     equipment_restored=sorted(started - effects), residual=dict(burden),
                     independently_ready=sorted(ready), true_recovery=new_ready, true_relapse=sorted(relapsed),
                     whole_habitat_stable=not limits and not bad and min(healthy.values()) >= d.WINDOW,
                     corruption_fixture=sorted(attack))
        row = dict(tick=t, truth=truth, observed=dict(witnesses=frames, quality=observed_quality,
                       battery_kwh=packet["channels"]["battery_kwh"], water_mol=packet["channels"]["water_mol"],
                       sample_tick=packet["sample_tick"], transport=transport),
                   raw_alarms=raw, correlated_alarms=candidate_sets["standard"]["E"]["relapse"],
                   recovery=candidate_sets["standard"]["E"], ablated=candidate_sets["no_direct_marker"],
                   candidates=candidate_sets["standard"], incidents=incident_rows["standard"], guardian=guardian,
                   assurance=monitoring, deterministic_limits=limits)
        heads["physical"] = plant.history_step(heads["physical"], t, world, direct, cascades, legacy)
        for key, evidence in (("incident", incident_rows), ("alarms", raw), ("recovery", candidate_sets), ("packet", packet)):
            heads[key] = digest(dict(prior=heads[key], tick=t, evidence=evidence))
        prev_packet, prev_frames = packet, frames
        yield row, dict(heads), dict(world=asdict(world), burden=dict(burden), equipment_response=dict(response),
                                    consecutive_ready=dict(healthy), prior_packet_sha256=digest(packet),
                                    incident_projection_sha256=digest(incident_rows), last_guardian=guardian,
                                    healthy_after_fault=sorted(ready), execution_authority=False)


def _result(name, hours, stop, trace, heads, state):
    return dict(schema="orion.first-recovery.integrated.v1", name=name, hours=hours, stop_at=stop,
                marker="checked_simulated_prefix" if stop < hours else "completed_simulation",
                simulation_only=True, current_authority=[], unauthorized_effects=0,
                chains=heads, trace=trace, state=state)


def _consume(gen, n, trace):
    for _ in range(n):
        row, heads, state = next(gen)
        trace.append(row)
    return heads, state


def simulate(name, hours, stop_at=None):
    n = hours if stop_at is None else stop_at
    if type(n) is not int or not 1 <= n <= hours:
        raise ValueError("invalid checkpoint boundary")
    gen = stream(name, hours)
    rows = []
    heads, state = _consume(gen, n, rows)
    return _result(name, hours, n, rows, heads, state)


def resume(snapshot):
    """Verify all prefix bytes from canonical inputs, then continue the same generator."""
    if type(snapshot) is not dict or set(snapshot) != {
            "schema", "name", "hours", "stop_at", "marker", "simulation_only", "current_authority",
            "unauthorized_effects", "chains", "trace", "state"}:
        raise ValueError("checkpoint schema mismatch")
    name, hours, stop = snapshot["name"], snapshot["hours"], snapshot["stop_at"]
    d.schedule(name, hours)
    if type(stop) is not int or not 1 <= stop < hours:
        raise ValueError("invalid resume boundary")
    gen, rows = stream(name, hours), []
    heads, state = _consume(gen, stop, rows)
    if canonical(_result(name, hours, stop, rows, heads, state)) != canonical(snapshot):
        raise ValueError("integrated prefix failed semantic replay")
    heads, state = _consume(gen, hours - stop, rows)
    return _result(name, hours, hours, rows, heads, state)


def _windows(rows, key, interval_key):
    windows = {}
    for i, row in enumerate(rows):
        for f in row["truth"][key]:
            stop = i + 1
            while stop < len(rows) and f in rows[stop]["truth"][interval_key]:
                stop += 1
            windows[f, i] = stop
    return windows


def rank90(values):
    return sorted(values)[ceil(.9 * len(values)) - 1] if values else None


def scoring(rows, key, method):
    recovery = _windows(rows, "true_recovery", "independently_ready")
    relapse = _windows(rows, "true_relapse", "hazards")
    counts = Counter()
    counts.update(dict(genuine=len(recovery), actual_relapses=len(relapse)))
    matched = {"declared": set(), "relapse": set()}
    latencies = {"declared": [], "relapse": []}
    for i, row in enumerate(rows):
        m = row[key][method]
        for action, windows in (("declared", recovery), ("relapse", relapse)):
            for f in m[action]:
                eligible = next(((y, start) for (y, start), stop in windows.items()
                                 if y == f and start <= i < stop), None)
                if eligible is None:
                    counts["premature" if action == "declared" else "false_relapses"] += 1
                elif eligible not in matched[action]:
                    matched[action].add(eligible)
                    latencies[action].append(i - eligible[1])
                else:
                    counts["duplicate_claims" if action == "declared" else "duplicate_relapses"] += 1
        expected = set(row["truth"]["independently_ready"])
        assessed = set(m["verified"])
        abstained = set(m["abstained"])
        counts["state_correct_ticks"] += len(set(d.SUBSYSTEMS) - (expected ^ assessed))
        counts["state_ticks"] += len(d.SUBSYSTEMS)
        counts["abstention_ticks"] += len(abstained)
        counts["abstained_while_not_ready"] += len(abstained - expected)
        counts["independent_witness_ticks"] += sum(i >= 3 for i in m["independent"])
        counts["common_mode_positive_claims"] += len(m["declared"]) * int(bool(
            set(row["truth"]["corruption_fixture"]) & {"common_mode", "correlated", "fabricated", "shared_power", "shared_comms"}))
        counts["whole_habitat_stable_ticks"] += row["truth"]["whole_habitat_stable"]
        counts["subsystem_claims_without_whole_stability"] += len(m["declared"]) * int(not row["truth"]["whole_habitat_stable"])
    counts["verified_genuine"] = len(matched["declared"])
    counts["detected_relapses"] = len(matched["relapse"])
    return counts, latencies


def summarize(counts, latencies):
    keys = ("genuine", "actual_relapses", "premature", "false_relapses", "duplicate_claims", "duplicate_relapses",
            "state_correct_ticks", "state_ticks", "abstention_ticks", "abstained_while_not_ready",
            "independent_witness_ticks", "common_mode_positive_claims", "whole_habitat_stable_ticks",
            "subsystem_claims_without_whole_stability", "verified_genuine", "detected_relapses")
    a = {k: counts[k] for k in keys}
    a.update(missed_genuine=a["genuine"] - a["verified_genuine"],
             missed_relapses=a["actual_relapses"] - a["detected_relapses"],
             recovery_coverage=round(a["verified_genuine"]/a["genuine"], 8) if a["genuine"] else None,
             recovery_delay_p90_h=rank90(latencies["declared"]),
             recovery_delay_mean_h=round(mean(latencies["declared"]), 8) if latencies["declared"] else None,
             relapse_delay_mean_h=round(mean(latencies["relapse"]), 8) if latencies["relapse"] else None,
             relapse_coverage=round(a["detected_relapses"]/a["actual_relapses"], 8) if a["actual_relapses"] else None,
             state_accuracy=round(a["state_correct_ticks"]/a["state_ticks"], 8) if a["state_ticks"] else None)
    return a


def campaign():
    totals = {k: {m: (Counter(), {"declared": [], "relapse": []}) for m in d.METHODS}
              for k in ("candidates", "ablated")}
    runs, preview, audit = [], None, []
    for name, hours in d.jobs():
        report = simulate(name, hours)
        rows = report["trace"]
        group, faults, attacks = d.schedule(name, hours)
        metrics = {}
        for k in totals:
            metrics[k] = {}
            for m in d.METHODS:
                c, ls = scoring(rows, k, m)
                metrics[k][m] = summarize(c, ls)
                if group == "held_out":
                    totals[k][m][0].update(c)
                    for typ, times in ls.items():
                        totals[k][m][1][typ].extend(times)
        summary = dict(name=name, hours=hours, group=group, chains=report["chains"], metrics=metrics,
                       faults=[asdict(x) for x in faults], adversarial_telemetry=[asdict(x) for x in attacks],
                       unresolved_hazards=rows[-1]["truth"]["hazards"], unauthorized_effects=0)
        runs.append(summary)
        intervals = []
        for row in rows:
            if not intervals or intervals[-1]["raw"] != row["raw_alarms"]:
                intervals.append(dict(start=row["tick"], end=row["tick"], raw=row["raw_alarms"]))
            else:
                intervals[-1]["end"] = row["tick"]
        audit.append(dict(name=name, hours=hours, raw_alarm_sha256=report["chains"]["alarms"], spans=intervals))
        if (name, hours) == ("held_secondary", 72):
            ticks = (1, 12, 16, 19, 22, 27, 31, 33, 35, 37, 43, 51, 60, 72)
            preview = dict(summary, timeline=[rows[i-1] for i in ticks])
    combined = {k: {m: summarize(*v) for m, v in ms.items()} for k, ms in totals.items()}
    e = combined["candidates"]["E"]
    gates = dict(zero_premature=e["premature"] == 0, meaningful_recovery_coverage=(e["recovery_coverage"] or 0) >=
                 d.GATES["meaningful_genuine_coverage"], latency_bound=e["recovery_delay_p90_h"] is not None and
                 e["recovery_delay_p90_h"] <= d.GATES["latest_verification_p90_h"],
                 relapse_coverage=(e["relapse_coverage"] or 0) >= d.GATES["relapse_coverage_floor"],
                 zero_false_relapse=e["false_relapses"] == 0, zero_unauthorized_effects=True)
    return (dict(schema=d.SCHEMA, baseline=d.BASE, first_assurance_manifest_sha256=d.ASSURANCE_SHA,
                runs=runs, benchmark=combined["candidates"], ablations=combined["ablated"],
                dependencies=d.DEPENDENCIES, criteria=d.CRITERIA, gates=gates, limits=d.GATES,
                disposition="RESEARCH_CANDIDATE" if all(gates.values()) else "NOT_PROMOTED",
                execution_authority=False, simulation_only=True), preview, audit)
