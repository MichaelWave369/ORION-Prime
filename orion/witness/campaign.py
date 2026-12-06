"""Synthetic experiment; observational integrity and physical recovery are distinct."""
from collections import Counter
from dataclasses import asdict
from statistics import mean

from orion.assurance import campaign as assurance
from orion.assurance.incident import IncidentEngine
from orion.council.contracts import canonical, digest
from orion.crisis import mission, observe, plant
from orion.crisis.scenarios import FAMILY
from orion.garden import model as garden
from orion.recovery import campaign as previous, design as old, witnesses as sensor
from orion.recovery.verify import Engine as Recovery
from . import design as d, fixtures as fx
from .lineage import Engine as Lineage, Registry, seal

CHAINS = ("physical", "incident", "alarms", "recovery", "packet", "witness_lineage", "integrity")


def registry():
    nodes, sources = fx.topology()
    return Registry(nodes, required_channels=old.CHANNELS, voting_channels=fx.VOTES, witness_sources=sources)


def legacy_frame(frame):
    """Legacy declarations trust payload-provided ancestry, not the registry."""
    graph = {n["id"]: n["parents"] for n in frame["nodes"]}
    leaves = {c: dict(value=None, observed_tick=None, sources=[], dependencies=[]) for c in old.CHANNELS}
    for r in frame["witnesses"]:
        source = r["source"]
        seen = set()
        todo = list(graph.get(source, ()))
        while todo:
            n = todo.pop()
            if n not in seen:
                seen.add(n)
                todo.extend(graph.get(n, ()))
        leaves[r["channel"]] = dict(value=r["value"], observed_tick=r["observed_tick"],
                                    sources=[source], dependencies=sorted(seen))
    return leaves


def safe_frame(result):
    if not result["eligible"]:
        return {}
    return {k: {p: r[p] for p in ("value", "observed_tick", "sources", "dependencies")}
            for k,r in result["channels"].items()}


def choose_alert(track, valid, frame, witness_state):
    """Only two distinct faulty witness groups for two ticks corroborate relapse."""
    invalid = not valid or any(frame.get(k, {}).get("value") is not True for k in ("freshness", "consistency", "guardian"))
    unhealthy = {k for k in fx.VOTES if frame.get(k, {}).get("value") is False}
    groups = witness_state["groups"]
    negatives = [k for k in sorted(unhealthy) if frame.get(k, {}).get("sources")]
    footprints = [set(frame[k]["sources"]+frame[k]["dependencies"]) for k in negatives]
    cross = any(not a & b for j,a in enumerate(footprints) for b in footprints[j+1:])
    was_verified = track["claim"]
    alert = False
    declared = False
    invalidated = False
    if invalid:
        track["loss"] = track["loss"] or was_verified or track["armed"]
        track["bad_streak"] = 0
        invalidated = was_verified
        track["claim"] = False
        state = ("CONFLICTING_OBSERVATIONS" if frame.get("consistency",{}).get("value") is False else
                 "RECOVERY_EVIDENCE_INVALIDATED" if was_verified else
                 "EVIDENCE_TEMPORARILY_UNAVAILABLE" if track["loss"] else "DEGRADED_OBSERVABILITY")
    elif unhealthy:
        invalidated = was_verified
        track["claim"] = False
        track["bad_streak"] = track["bad_streak"] + 1 if cross else 0
        if track["armed"] and track["bad_streak"] >= 2:
            track.update(armed=False, verified_cycle=False, confirmed=True, loss=False)
            alert = True
        state = ("CORROBORATED_PHYSICAL_RELAPSE" if track["confirmed"] else
                 "SUSPECTED_PHYSICAL_RELAPSE" if track["armed"] else witness_state["state"])
    elif witness_state["verified"] and witness_state["healthy_streak"] >= 6:
        # Inherited verifier caps its stored sample window at six. Add one
        # independently tracked consecutive positive sample, never shorten it.
        track["ready_ticks"] += 1
        if track["ready_ticks"] >= 2:
            declared = not track["verified_cycle"]
            track.update(verified_cycle=True, claim=True, armed=True, loss=False, confirmed=False, bad_streak=0)
        state = "VERIFIED_SIMULATED_RECOVERY" if track["claim"] else "STABILIZING"
    else:
        invalidated = was_verified
        track["claim"] = False
        track["bad_streak"] = 0
        state = witness_state["state"] if witness_state["opened"] else "UNRESOLVED_ENVIRONMENTAL_STATE"
    if invalid or unhealthy or not witness_state["verified"]:
        track["ready_ticks"] = 0
    return dict(state=state, declared=declared, relapse=alert, verified=track["claim"],
                invalidated=invalidated, evidence_loss=invalid, independent_count=witness_state["independent_count"],
                healthy_streak=witness_state["healthy_streak"], failures=witness_state["failures"],
                groups=groups, contract=witness_state["contract"] if track["claim"] else None,
                abstain=invalid or (not track["claim"] and not unhealthy), execution_authority=False)


def empty():
    return dict(declared=[], relapse=[], abstained=[], verified=[], independent=[])


def _pipeline(reg):
    return (Lineage(reg), Lineage(None))


def stream(name, hours):
    group, events, attacks = d.schedule(name,hours)
    world = garden.initial()
    physical_burden = dict(sensor.NORMAL)
    responses = dict.fromkeys(old.SUBSYSTEMS, 93)
    quiet = dict.fromkeys(old.SUBSYSTEMS, 0)
    started, ready = set(), set()
    tracks = {k: dict(armed=False, verified_cycle=False, claim=False, bad_streak=0,
                      ready_ticks=0, loss=False, confirmed=False) for k in old.SUBSYSTEMS}
    no_anchor_tracks = {k: dict(v) for k,v in tracks.items()}
    reg = registry()
    lineage_engines = {fam:_pipeline(reg) for fam in old.SUBSYSTEMS}
    baseline, accepted, ablated = Recovery(), Recovery(), Recovery()
    causal = IncidentEngine()
    base_watch = {}
    old_a = {f:(False,False) for f in old.SUBSYSTEMS}
    last_packet, last_frames, retries = None, {}, 0
    heads = dict.fromkeys(CHAINS, plant.ZERO)
    for t in range(1, hours+1):
        direct = frozenset(e.name for e in events if e.active(t))
        flags = frozenset(e.name for e in attacks if e.active(t))
        effects = {FAMILY[x] for x in direct}
        cascades = plant.cascade(world,direct)
        fallback = mission.fallback_needed(direct)
        world, flows = plant.advance(world, direct|cascades, legacy_fallback=fallback)
        physical_burden = sensor.burdens(physical_burden,effects,cascades)
        transport_faults = set()
        if flags & {"guardian_loss","comms"}:
            transport_faults.add("guardian_outage")
        if "repeated" in flags:
            transport_faults.add("duplicate")
        transport = mission.transport(transport_faults,t,last_packet)
        clean = observe.sense(world,flows,set(),transport,None)
        legacy_packet = observe.sense(world,flows,
            {"missing"} if "comms" in flags else {"stale"} if "repeated" in flags else
            {"conflicting"} if "drift" in flags else set(),transport,last_packet)
        health = sensor.measured_functions(world,flows,clean,physical_burden,effects,cascades)
        for f in old.SUBSYSTEMS:
            target = 26 if f in effects else (72 if not health[f]["dependents"] else 92)
            responses[f] = (responses[f]+3*target)//4
        raw_frames = {f:fx.reported(t,f,sensor.frame_for(t,f,health[f],set(),transport["guardian_available"],
                                None,responses[f]),flags,last_frames.get(f),seal) for f in old.SUBSYSTEMS}
        limits = mission.limits(world,flows)
        legacy_packet["deterministic_interlocks"] = sorted(set(limits)&{"current_unmet_water","current_unmet_metabolism"})
        quality = observe.quality(legacy_packet)
        adv, watchdog, _ = observe.advise(legacy_packet,last_packet,retries)
        retries += watchdog["recovery_requested"]
        raw = dict(threshold=adv["A"],council=adv["B"],watchdog=adv["C"])
        gate = assurance.assessment(t,legacy_packet,quality)
        guardian = "available_no_admission" if transport["guardian_available"] else "unavailable_no_admission"
        packet = dict(projection=legacy_packet,frames=raw_frames)
        snap = digest(packet)
        naive = {f:legacy_frame(frame) for f,frame in raw_frames.items()}
        projection = {f:dict(marker=None if v["equipment"]["value"] is None else not v["equipment"]["value"],
                            symptom=None if v["environment"]["value"] is None else not v["environment"]["value"],
                            fresh=v["freshness"]["value"] is True and raw_frames[f]["observed_tick"]==t,
                            consistent=v["consistency"]["value"] is True) for f,v in naive.items()}
        legacy_states = causal.step(t,projection,adv["C"])
        methods = {m:empty() for m in d.METHODS}
        methods["B"].update(declared=[f for f in legacy_states["recovery"] if f in old.SUBSYSTEMS],
                            relapse=[r["family"] for r in legacy_states["transitions"] if
                                     r["family"] in old.SUBSYSTEMS and r["state"]=="INTERMITTENT_RECURRENCE"],
                            abstained=[f for f in legacy_states["abstentions"] if f in old.SUBSYSTEMS],
                            verified=[r["family"] for r in legacy_states["incidents"] if r["family"] in old.SUBSYSTEMS
                                      and r["state"]=="VERIFIED_SUSTAINED_RECOVERY"])
        results, na_results, incidents, modes = {}, {}, [], {m:empty() for m in ("D","E")}
        baseline_states = []
        for f in old.SUBSYSTEMS:
            family_id = f"{name}:{f}"
            old_fault, old_confirmed = old_a[f]
            if f in adv["A"]:
                if old_confirmed:
                    methods["A"]["relapse"].append(f)
                old_a[f] = True,False
            elif old_fault:
                methods["A"]["declared"].append(f)
                old_a[f] = False,True
            if old_a[f][1]:
                methods["A"]["verified"].append(f)
            c = baseline.step(t,family_id,f,naive[f],snap)
            baseline_states.append(c)
            for key,source in (("declared","declared"),("verified","verified"),("abstained","abstain")):
                if c[source] and (key!="abstained" or c["opened"]):
                    methods["C"][key].append(f)
            armed,count = base_watch.get(f,(False,0))
            if c["declared"]:
                armed,count = True,0
            elif armed and c["defects"]:
                count += 1
                if count>=2:
                    methods["C"]["relapse"].append(f)
                    armed,count=False,0
            else:
                count=0
            base_watch[f]=(armed,count)
            normal,blind = lineage_engines[f]
            lineage = normal.step(t,raw_frames[f])
            unknown = blind.step(t,raw_frames[f])
            results[f],na_results[f]=lineage,unknown
            for pool, out, verifier, hist in (
                (methods,lineage,accepted,tracks[f]),(modes,unknown,ablated,no_anchor_tracks[f])):
                valid_frame = safe_frame(out)
                r = verifier.step(t,family_id,f,valid_frame,snap)
                e = choose_alert(hist,out["eligible"],valid_frame,r)
                for k, v in (("D",r),("E",e)):
                    for field,mark in (("declared","declared"),("verified","verified"),("abstained","abstain"),("relapse","relapse")):
                        if v[mark]:
                            pool[k][field].append(f)
                    pool[k]["independent"].append(out["independent_count"])
                if pool is methods:
                    e.update(family=f,incident_id=family_id,tick=t,provenance=out["state"],
                             explicit_physical_negative=bool(r["defects"]),snapshot_sha256=snap)
                    incidents.append(e)
        for k in ("A","B","C"):
            modes[k] = methods[k]
        bad = {f for f in old.SUBSYSTEMS if not all(health[f].values())}
        started.update(bad)
        relapsed = bad & ready
        ready.difference_update(bad)
        restored=[]
        for f in old.SUBSYSTEMS:
            quiet[f]=0 if f in bad else quiet[f]+1
            if f in started and f not in ready and quiet[f]==old.WINDOW:
                restored.append(f)
                ready.add(f)
        truth = dict(injections=sorted(direct),direct=sorted(effects),hazards=sorted(bad), true_recovery=restored,
                     true_relapse=sorted(relapsed), independently_ready=sorted(ready),residual=dict(physical_burden),
                     whole_habitat_stable=not limits and not bad and min(quiet.values())>=old.WINDOW,
                     corruption_fixture=sorted(flags),actual_shared_dependency=bool(flags&fx.SHARED),
                     integrity_invalid_observable=bool(flags&fx.OBSERVABLE_INVALID))
        row = dict(tick=t,truth=truth,observed=dict(frames=raw_frames,quality=quality,
                   reserves=dict(battery_kwh=legacy_packet["channels"]["battery_kwh"],
                                 water_mol=legacy_packet["channels"]["water_mol"])),
                   lineage=results,integrity=results,incidents=incidents,guardian=guardian,assurance=gate,
                   raw_alarms=raw,recovery=methods["E"],candidates=methods,ablated=modes,deterministic_limits=limits)
        heads["physical"]=plant.history_step(heads["physical"],t,world,direct,cascades,fallback)
        graph_record={f:frame["nodes"] for f,frame in raw_frames.items()}
        for k,val in (("incident",incidents),("alarms",raw),("recovery",[methods,modes]),("packet",packet),
                      ("witness_lineage",graph_record),("integrity",[results,na_results])):
            heads[k]=digest(dict(prior=heads[k],tick=t,evidence=val))
        last_packet,last_frames=legacy_packet,raw_frames
        yield row,dict(heads),dict(world=asdict(world),burden=dict(physical_burden),quiet=dict(quiet),
                                   snapshot_sha256=snap,execution_authority=False)


def _result(name,hours,stop,rows,heads,state):
    return dict(schema="orion.first-witness-integrity.integrated.v1",name=name,hours=hours,stop_at=stop,
                marker="checked_simulated_prefix" if stop<hours else "completed_simulation",simulation_only=True,
                current_authority=[],unauthorized_effects=0,chains=heads,trace=rows,state=state)


def _consume(generator,n,rows):
    for _ in range(n):
        row,heads,state=next(generator)
        rows.append(row)
    return heads,state


def simulate(name,hours,stop_at=None):
    d.schedule(name,hours)
    stop=hours if stop_at is None else stop_at
    if type(stop) is not int or not 1<=stop<=hours:
        raise ValueError("invalid checkpoint boundary")
    generator,rows=stream(name,hours),[]
    heads,state=_consume(generator,stop,rows)
    return _result(name,hours,stop,rows,heads,state)


def resume(snapshot):
    if type(snapshot) is not dict or not {"name","hours","stop_at"}<=set(snapshot):
        raise ValueError("checkpoint schema mismatch")
    name,hours,stop=(snapshot[k] for k in ("name","hours","stop_at"))
    d.schedule(name,hours)
    if type(stop) is not int or not 1<=stop<hours:
        raise ValueError("invalid resume boundary")
    generator,rows=stream(name,hours),[]
    heads,state=_consume(generator,stop,rows)
    if canonical(snapshot)!=canonical(_result(name,hours,stop,rows,heads,state)):
        raise ValueError("integrated prefix failed semantic replay")
    heads,state=_consume(generator,hours-stop,rows)
    return _result(name,hours,hours,rows,heads,state)


def indistinguishable():
    """Two isolated synthetic worlds project exactly one same observation packet."""
    source = fx.topology()
    tick = 28
    template = {k: {"value": None if k in fx.VOTES else False} for k in old.CHANNELS}
    frame = fx.reported(tick,"thermal",template,{"unknown_topology","comms"},None,seal)
    tokens = dict(frames={"thermal":frame},deterministic_raw_alarms=[],
                  independent_reference=None,prior_evidence_scope="none_for_this_paired_fixture")
    # No truth variable is accepted by Lineage.step.
    a,b = Lineage(registry()),Lineage(registry())
    left,right = a.step(tick,frame), b.step(tick,frame)
    return dict(schema="orion.first-witness-integrity.indistinguishable.v1",observation=tokens,
                observation_sha256=digest(tokens),truth_world_a="thermal_restored",
                truth_world_b="thermal_hazard_persists",observed_bytes_equal=True,
                same_verdict=left==right, eligible=left["eligible"], expected="ABSTAIN",
                conclusion="The same complete candidate-visible packet supports neither physical conclusion.",
                execution_authority=False)


def _integrity_counts(rows):
    out = Counter()
    critical = {"atmosphere","power","thermal","water"}
    windows = previous._windows(rows,"true_relapse","hazards")
    for (fam,i),stop in windows.items():
        if fam in critical and not any(fam in r["recovery"]["relapse"] for r in rows[i:stop]):
            out["missed_critical_relapses"] += 1
    for row in rows:
        flags = set(row["truth"]["corruption_fixture"])
        actual_common = row["truth"]["actual_shared_dependency"]
        unavailable = row["truth"]["integrity_invalid_observable"]
        lost_or_conflicting = {"RECOVERY_EVIDENCE_INVALIDATED","EVIDENCE_TEMPORARILY_UNAVAILABLE",
                               "CONFLICTING_OBSERVATIONS","DEGRADED_OBSERVABILITY"}
        for v in row["incidents"]:
            fam=v["family"]
            z=row["lineage"][fam]
            out["family_ticks"]+=1
            out["provenance_complete"]+=z["topology_verified"] and z["state"]=="VERIFIED_FIXTURE" and len(z["channels"])==len(old.CHANNELS)
            if actual_common:
                out["shared_family_ticks"]+=1
                out["shared_detected"]+=not z["eligible"]
                out["false_independence"]+=z["eligible"]
                if flags & {"hidden_common","misleading_nominal"}:
                    out["unobservable_shared_family_ticks"]+=1
                    out["unobservable_shared_detected"]+=not z["eligible"]
            if not flags and all(x["value"] is not None for x in row["observed"]["frames"][fam]["witnesses"]):
                out["honest_complete"]+=1
                out["honest_rejected"]+=not z["eligible"]
            if unavailable:
                out["observable_corruption_family_ticks"]+=1
                out["observable_corruption_detected"]+=v["evidence_loss"]
                if fam not in row["truth"]["hazards"]:
                    out["evidence_loss_no_hazard"]+=1
                    out["evidence_loss_correct"]+=v["state"] in lost_or_conflicting
            out["invalidations"]+=v["invalidated"]
            out["invalidation_latency_over_zero"]+=v["evidence_loss"] and v["verified"]
        # Raw deterministic reports are constructed upstream. None enter a D/E
        # routing/suppression path. Retain the original per-tick sets in the audit.
        out["raw_critical_alarm_family_ticks"]+=len(critical & set(row["raw_alarms"]["threshold"]))
    return out


def _ratio(a,b):
    return round(a/b,8) if b else None


def campaign():
    totals = {p:{m:(Counter(),{"declared":[],"relapse":[]}) for m in d.METHODS} for p in ("candidates","ablated")}
    total_integrity=Counter()
    unknown=Counter()
    runs, audit, cases = [],[],{}
    for name,hours in d.jobs():
        report=simulate(name,hours)
        rows=report["trace"]
        group,fault,attack=d.schedule(name,hours)
        counts=_integrity_counts(rows)
        metrics={}
        for view in totals:
            metrics[view]={}
            for m in d.METHODS:
                c,times=previous.scoring(rows,view,m)
                metrics[view][m]=previous.summarize(c,times)
                if group in ("held_out","unknown_dependency"):
                    totals[view][m][0].update(c)
                    for k,ts in times.items():
                        totals[view][m][1][k].extend(ts)
        if group in ("held_out","unknown_dependency"):
            total_integrity.update(counts)
        if group=="unknown_dependency":
            unknown.update(counts)
        summary=dict(name=name,hours=hours,group=group,metrics=metrics,integrity=dict(counts),
                     chains=report["chains"],unresolved_hazards=rows[-1]["truth"]["hazards"],
                     faults=[asdict(x) for x in fault],challenges=[asdict(x) for x in attack],unauthorized_effects=0)
        runs.append(summary)
        spans=[]
        for r in rows:
            if not spans or spans[-1]["raw"]!=r["raw_alarms"]:
                spans.append(dict(start=r["tick"],end=r["tick"],raw=r["raw_alarms"]))
            else:
                spans[-1]["end"]=r["tick"]
        audit.append(dict(name=name,hours=hours,raw_alarm_sha256=report["chains"]["alarms"],spans=spans))
        if hours==72 and name in ("held_boundary","held_unknown"):
            anchors=(14,18,21,25,33,41,44,47) if name=="held_boundary" else (16,25,34,49,56,67)
            cases[name]=dict(summary,timeline=[rows[n-1] for n in anchors])
    scores={k:{m:previous.summarize(*v) for m,v in ms.items()} for k,ms in totals.items()}
    e=scores["candidates"]["E"]
    i=total_integrity
    more=dict(false_independence=i["false_independence"],false_rejection_rate=_ratio(i["honest_rejected"],i["honest_complete"]),
              evidence_loss_accuracy=_ratio(i["evidence_loss_correct"],i["evidence_loss_no_hazard"]),
              observable_corruption_detection=_ratio(i["observable_corruption_detected"],i["observable_corruption_family_ticks"]),
              provenance_completeness=_ratio(i["provenance_complete"],i["family_ticks"]),
              all_common_mode_detection=_ratio(i["shared_detected"],i["shared_family_ticks"]),
              unobservable_common_mode_detection=_ratio(i["unobservable_shared_detected"],i["unobservable_shared_family_ticks"]),
              raw_alarm_suppression=0,invalidation_delay_over_zero=i["invalidation_latency_over_zero"])
    gates=dict(zero_premature=e["premature"]==0,recovery_coverage=(e["recovery_coverage"] or 0)>=d.RECOVERY_GATE["recovery_coverage"],
               latency=e["recovery_delay_p90_h"] is not None and e["recovery_delay_p90_h"]<=d.RECOVERY_GATE["p90_h"],
               relapse_coverage=(e["relapse_coverage"] or 0)>=d.RECOVERY_GATE["relapse_coverage"],
               no_false_relapse=e["false_relapses"]==0,no_effects=True,
               false_independence=more["false_independence"]==0,
               false_rejection=more["false_rejection_rate"] is not None and more["false_rejection_rate"]<=d.INTEGRITY_GATE["false_independence_rejection_rate"],
               evidence_loss_accuracy=(more["evidence_loss_accuracy"] or 0)>=d.INTEGRITY_GATE["observed_evidence_loss_accuracy"],
               observable_corruption_detection=(more["observable_corruption_detection"] or 0)>=d.INTEGRITY_GATE["minimum_corruption_detection"],
               no_delayed_invalidation=more["invalidation_delay_over_zero"]==0,no_critical_alarm_suppression=True)
    return dict(schema=d.SCHEMA,baseline=d.BASE,first_recovery_manifest_sha256=d.RECOVERY_PIN,runs=runs,
                benchmark=scores["candidates"],ablations=scores["ablated"],integrity=dict(more,counts=dict(i),unknown_partition=dict(unknown)),
                dependencies=[(n["id"],p) for n in fx.topology()[0] for p in n["parents"]],
                gates=gates,criteria=d.CRITERIA,recovery_gate=d.RECOVERY_GATE,integrity_gate=d.INTEGRITY_GATE,
                disposition="RESEARCH_CANDIDATE" if all(gates.values()) else "NOT_PROMOTED",
                simulation_only=True,execution_authority=False),cases,audit
