"""A single authoritative synthetic plant, read-only observable projections."""
from collections import Counter
from dataclasses import asdict

from orion.assurance import campaign as assurance
from orion.council.contracts import canonical,digest
from orion.crisis import mission,observe,plant
from orion.crisis.scenarios import FAMILY
from orion.garden import model as garden
from orion.recovery import campaign as old,witnesses as sensor,design as rd
from orion.recovery.verify import Engine as Recover
from orion.witness import campaign as wi,fixtures as wf
from orion.witness.lineage import Engine as Lineage,seal
from . import adviser,design as d,references,subhour

CHAINS=wi.CHAINS+("observation_selection",)
FAMILIES=rd.SUBSYSTEMS
MODES=("candidates","no_reference","compromised_reference")


def _sample(world,flows,basis,family,response,residue):
    """No injected fault or recovery label in this reference ABI."""
    ch=basis["channels"]
    pressure=abs(ch["habitat_pressure_ratio"]-1)
    oxygen=abs(ch["habitat_o2_ratio"]-1)
    pressure_remote=abs(ch["service_pressure_ratio"]-1)
    thermal=max(0,ch["temperature_excursion_k"])/12
    water=max(0,(1350-ch["water_mol"])/850)
    energy=max(0,(33-ch["battery_kwh"])/33)
    crop=max(0,(36-ch["standing_mol"])/36)
    reserve=dict(atmosphere=min(1.,3*max(pressure,oxygen)),thermal=thermal,water=water,power=energy,ecosystem=crop)[family]
    local=thermal if family=="thermal" else reserve
    damage=min(1.5,residue/140)
    equipment=max(0,(92-response)/75)
    balance=max(reserve,damage*.7)
    remote=max(pressure_remote*2,oxygen) if family=="atmosphere" else max(local*.9,damage*.60)
    return dict(temperature=local,inflow=balance,outflow=0.,mass_in=balance,mass_out=0.,
                reserve=reserve,response=equipment,remote=remote,
                alternate=max(reserve*.85,equipment*.70,damage*.75),
                time_skew=0.,health=0.)


def _old_claim(row,fam,out):
    for k,p in (("declared","declared"),("verified","verified"),("abstained","abstain")):
        if row[p] and (k!="abstained" or row.get("opened",True)):
            out[k].append(fam)


def _a_relapse(track,row,out,f):
    watching,n=track
    if row["declared"]:
        return True,0
    if row["defects"] and watching:
        n+=1
        if n>=2:
            out["relapse"].append(f)
            return False,0
        return True,n
    return watching,0


def _watch():
    return dict(armed=False,verified_cycle=False,claim=False,bad_streak=0,ready_ticks=0,loss=False,confirmed=False)


def _update(track,qualified,result,claim,method):
    hypothesis=result["hypotheses"]
    was=track["active"]
    declaration=relapse=False
    if not qualified:
        track.update(active=False,unhealthy=0)
        state="EVIDENCE_UNAVAILABLE"
    elif hypothesis==["hazard"]:
        track["unhealthy"]+=1
        track["active"]=False
        if track["seen_recovery"] and (track["unhealthy"]>=2 or
             (method=="E" and result["independent_primary_negative"] and result["verified_reference_count"])):
            relapse=True
            track["seen_recovery"]=False
            track["cycle"]=False
        state="CORROBORATED_RELAPSE" if relapse else "LOCAL_HAZARD_SUPPORTED"
    elif hypothesis==["healthy"] and claim["verified"]:
        declaration=not track["cycle"]
        track.update(active=True,seen_recovery=True,cycle=True,unhealthy=0)
        state="VERIFIED_SIMULATED_RECOVERY"
    else:
        track.update(active=False,unhealthy=0)
        state="COMPETING_HYPOTHESES" if len(hypothesis)>1 else "RECOVERY_NOT_YET_VERIFIED"
    return dict(state=state,declared=declaration,relapse=relapse,verified=track["active"],
                abstain=len(hypothesis)>1 or not qualified,invalidation=was and not track["active"],
                hypotheses=hypothesis,contract=claim["contract"] if track["active"] else None,
                execution_authority=False)


def stream(name,hours):
    _,faults,primary_faults,ref_faults=d.schedule(name,hours)
    world=garden.initial()
    burden=dict(sensor.NORMAL)
    response=dict.fromkeys(FAMILIES,93)
    quiet=dict.fromkeys(FAMILIES,0)
    started,ready=set(),set()
    registry=wi.registry()
    lineage={f:Lineage(registry) for f in FAMILIES}
    inherited,new=Recover(),Recover()
    legacy_relapse={f:(False,0) for f in FAMILIES}
    witness_watch={f:_watch() for f in FAMILIES}
    states={(mode,m,f):dict(active=False,cycle=False,seen_recovery=False,unhealthy=0)
            for mode in MODES for m in ("C","D","E") for f in FAMILIES}
    credits={m:dict.fromkeys(FAMILIES,0) for m in MODES}
    prior_packet,prior_frames,prior_refs=None,{},{}
    watch_retries=0
    heads=dict.fromkeys(CHAINS,plant.ZERO)
    for t in range(1,hours+1):
        direct=frozenset(x.name for x in faults if x.active(t))
        pf=frozenset(x.name for x in primary_faults if x.active(t))
        rf=frozenset(x.name for x in ref_faults if x.active(t))
        families={FAMILY[k] for k in direct}
        cascade=plant.cascade(world,direct)
        fallback=mission.fallback_needed(direct)
        world,flows=plant.advance(world,direct|cascade,legacy_fallback=fallback)
        burden=sensor.burdens(burden,families,cascade)
        tr=mission.transport(({"guardian_outage"} if pf&{"comms","guardian_loss"} else set())|
                             ({"duplicate"} if "repeated" in pf else set()),t,prior_packet)
        clean=observe.sense(world,flows,set(),tr,None)
        old_packet=observe.sense(world,flows,
            {"missing"} if "comms" in pf else {"stale"} if "repeated" in pf else
            {"conflicting"} if "drift" in pf else set(),tr,prior_packet)
        health=sensor.measured_functions(world,flows,clean,burden,families,cascade)
        for f in FAMILIES:
            target=25 if f in families else 74 if not health[f]["dependents"] else 93
            response[f]=(response[f]+3*target)//4
        frames={f:wf.reported(t,f,sensor.frame_for(t,f,health[f],set(),tr["guardian_available"],
                              None,response[f]),pf,prior_frames.get(f),seal) for f in FAMILIES}
        limits=mission.limits(world,flows)
        old_packet["deterministic_interlocks"]=sorted(set(limits)&{"current_unmet_water","current_unmet_metabolism"})
        transport=observe.quality(old_packet)
        votes,watchdog,_=observe.advise(old_packet,prior_packet,watch_retries)
        watch_retries+=watchdog["recovery_requested"]
        guardian="available_no_admission" if tr["guardian_available"] else "unavailable_no_admission"
        raw=dict(threshold=votes["A"],council=votes["B"],watchdog=votes["C"])
        primary_packet=dict(projection=old_packet,frames=frames)
        snap=digest(primary_packet)
        measured={f:_sample(world,flows,clean,f,response[f],burden[f]) for f in FAMILIES}
        refs={f:references.sample(tick=t,family=f,physical=measured[f],faults=tuple(sorted(rf)),
                                  prior=prior_refs.get(f)) for f in FAMILIES}
        tainted={f:references.sample(tick=t,family=f,physical=measured[f],
                          faults=tuple(sorted(rf|{"irreducible"})),prior=prior_refs.get(f))
                 if rf else refs[f] for f in FAMILIES}
        if (t-1)%d.BUDGET["window_h"]==0:
            credits={m:dict.fromkeys(FAMILIES,d.BUDGET["credits_per_family"]) for m in MODES}
        outcomes={m:{k:wi.empty() for k in d.METHODS} for m in MODES}
        records={}
        timeline=[]
        verifications={}
        mode_summaries={m:[] for m in MODES}
        acquisition={m:{k:dict(reads=0,cost=0,resolved=0,gain=0) for k in ("C","D","E")} for m in MODES}
        for f in FAMILIES:
            identity=f"{name}:{f}"
            old_row=inherited.step(t,identity,f,wi.legacy_frame(frames[f]),snap)
            old_out=outcomes["candidates"]["A"]
            _old_claim(old_row,f,old_out)
            legacy_relapse[f]=_a_relapse(legacy_relapse[f],old_row,old_out,f)
            v=lineage[f].step(t,frames[f])
            verifications[f]=v
            checked=wi.safe_frame(v)
            verified=new.step(t,identity,f,checked,snap)
            w=wi.choose_alert(witness_watch[f],v["eligible"],checked,verified)
            inherited_witness=outcomes["candidates"]["B"]
            _old_claim(w,f,inherited_witness)
            if w["relapse"]:
                inherited_witness["relapse"].append(f)
            for mode in MODES:
                for method,opt in (("C","none"),("D","fixed"),("E","bounded")):
                    metrology=refs[f] if mode!="compromised_reference" else tainted[f]
                    allow=verified["opened"] and (not states[mode,method,f]["active"] or bool(verified["defects"])
                                                  or t%3==0)
                    if mode=="no_reference":
                        opt="none"
                    budget=credits[mode][f]
                    s=adviser.assess(t,f,checked,metrology,opt,budget,allow)
                    if method=="E":
                        credits[mode][f]-=s["cost"]
                    q=acquisition[mode][method]
                    q["reads"]+=len(s["acquired"])
                    q["cost"]+=s["cost"]
                    q["resolved"]+=int(s["resolved_from_reference"])
                    q["gain"]+=int(s["resolved_from_reference"])
                    r=_update(states[mode,method,f],v["eligible"] and adviser._health(checked),s,verified,method)
                    out=outcomes[mode][method]
                    _old_claim(r,f,out)
                    if r["relapse"]:
                        out["relapse"].append(f)
                    out["independent"].append(v["independent_count"])
                    if method=="E":
                        mode_summaries[mode].append(dict(family=f,**s,**{k:v for k,v in r.items() if k not in
                                                                      ("hypotheses","execution_authority")}))
                    if mode=="candidates" and method=="E":
                        records[f]=dict(s,budget_remaining=credits[mode][f])
                        timeline.append(dict(r,family=f,incident_id=identity,tick=t,ref_acquired=s["acquired"],
                                             primary_topology=v["state"],healthy_streak=verified["healthy_streak"]))
        for mode in MODES[1:]:
            for m in ("A","B"):
                outcomes[mode][m]=outcomes["candidates"][m]
        bad={f for f in FAMILIES if not all(health[f].values())}
        started.update(bad)
        relapse=ready&bad
        ready.difference_update(bad)
        restored=[]
        for f in FAMILIES:
            quiet[f]=0 if f in bad else quiet[f]+1
            if f in started and f not in ready and quiet[f]==rd.WINDOW:
                restored.append(f);ready.add(f)
        truth=dict(injections=sorted(direct),hazards=sorted(bad),direct=sorted(families),
                   independently_ready=sorted(ready),true_recovery=restored,true_relapse=sorted(relapse),
                   brief_relapse=sorted({FAMILY[x.name] for x in faults if x.active(t) and
                                         (x.stop-x.start==1 or x.period>1 and x.live==1)}&relapse),
                   residual=dict(burden),whole_habitat_stable=not limits and not bad and
                   min(quiet.values())>=rd.WINDOW,corruption_fixture=sorted(pf),reference_fixture=sorted(rf))
        row=dict(tick=t,truth=truth,observed=dict(frames=frames,references=refs,quality=transport),
                 lineage=verifications,integrity=verifications,selection=records,incidents=timeline,
                 guardian=guardian,assurance=assurance.assessment(t,old_packet,transport),raw_alarms=raw,
                 recovery=outcomes["candidates"]["E"],deterministic_limits=limits,
                 reference_compromise=outcomes["compromised_reference"],no_reference=outcomes["no_reference"],
                 candidates=outcomes["candidates"],selection_arms=mode_summaries,acquisition=acquisition)
        heads["physical"]=plant.history_step(heads["physical"],t,world,direct,cascade,fallback)
        for k,value in (("incident",timeline),("alarms",raw),("recovery",outcomes),("packet",[primary_packet,refs,tainted]),
                       ("witness_lineage",{f:frame["nodes"] for f,frame in frames.items()}),
                       ("integrity",verifications),("observation_selection",[records,mode_summaries,acquisition])):
            heads[k]=digest(dict(prior=heads[k],tick=t,evidence=value))
        prior_packet,prior_frames,prior_refs=old_packet,frames,refs
        yield row,dict(heads),dict(world=asdict(world),quiet=dict(quiet),burden=dict(burden),
                                   selection_credits={k:dict(v) for k,v in credits.items()},snapshot_sha256=snap,execution_authority=False)


def _body(n,h,k,rows,heads,state):
    return dict(schema="orion.first-discriminating-observation.integrated.v1",name=n,hours=h,stop_at=k,
                marker="checked_simulated_prefix" if k<h else "completed_simulation",simulation_only=True,
                current_authority=[],unauthorized_effects=0,chains=heads,trace=rows,state=state)


def _consume(gen,n,rows):
    for _ in range(n):
        r,heads,state=next(gen)
        rows.append(r)
    return heads,state


def simulate(name,hours,stop_at=None):
    d.schedule(name,hours)
    k=hours if stop_at is None else stop_at
    if type(k) is not int or not 1<=k<=hours:
        raise ValueError("invalid checkpoint boundary")
    rows=[]
    heads,state=_consume(stream(name,hours),k,rows)
    return _body(name,hours,k,rows,heads,state)


def resume(snapshot):
    if type(snapshot) is not dict or not {"name","hours","stop_at"}<=set(snapshot):
        raise ValueError("invalid checkpoint schema")
    n,h,k=(snapshot[p] for p in ("name","hours","stop_at"))
    d.schedule(n,h)
    if type(k) is not int or not 1<=k<h:
        raise ValueError("invalid resume boundary")
    gen,rows=stream(n,h),[]
    heads,state=_consume(gen,k,rows)
    if canonical(snapshot)!=canonical(_body(n,h,k,rows,heads,state)):
        raise ValueError("integrated prefix failed semantic replay")
    heads,state=_consume(gen,h-k,rows)
    return _body(n,h,h,rows,heads,state)


def _ratio(a,b):
    return round(a/b,8) if b else None


def tally(rows):
    cnt=Counter()
    critical={"atmosphere","thermal","power","water"}
    windows=old._windows(rows,"true_relapse","hazards")
    for (fam,start),stop in windows.items():
        hit=any(fam in row["recovery"]["relapse"] for row in rows[start:stop])
        cnt["critical_relapse_episodes"]+=fam in critical
        cnt["critical_relapse_hits"]+=hit and fam in critical
        if fam in rows[start]["truth"]["brief_relapse"]:
            cnt["brief_relapses"]+=1
            cnt["brief_relapse_hits"]+=hit
    for row in rows:
        rflags=set(row["truth"]["reference_fixture"])
        pflags=set(row["truth"]["corruption_fixture"])
        for f in FAMILIES:
            e=row["selection"][f]
            if len(e["hypotheses"])==1:
                expected="hazard" if f in row["truth"]["hazards"] else "healthy"
                cnt["singletons"]+=1
                cnt["incorrect_confident"]+=e["hypotheses"][0]!=expected
            cnt["ambiguous"]+=len(e["hypotheses"])>1
            if pflags&{"hidden_common","misleading_nominal"}:
                cnt["hidden_common_family_ticks"]+=1
                hit=not row["lineage"][f]["eligible"] or e["status"]=="CONFLICT"
                cnt["hidden_common_detected"]+=hit
                cnt["false_independence"]+=not hit
            for name,x in row["observed"]["references"][f].items():
                domain=references.INSTRUMENTS[name].domain
                default={"missing":"thermal","delay":"thermal","drift":"thermal",
                         "independent":"thermal","provenance":"alternate_principle"}
                challenged=any((a.partition(":")[2] or default.get(a))==name or
                        a=="irreducible" or (a in {"spoof","correlated","shared"} and domain=="main") for a in rflags)
                if challenged:
                    cnt["reference_failures"]+=1
                    cnt["reference_failures_detected"]+=not adviser._qualified(row["tick"],x)
            cnt["raw_critical_alarm_ticks"]+=f in (critical&set(row["raw_alarms"]["threshold"]))
    return cnt


def campaign(paired):
    cum={m:{k:(Counter(),dict(declared=[],relapse=[])) for k in d.METHODS} for m in MODES}
    acq={m:{k:Counter() for k in ("C","D","E")} for m in MODES}
    by_partition={}
    fresh,preview,audit=[],{},[]
    integrity=Counter()
    for n,h in d.jobs():
        report=simulate(n,h)
        rows=report["trace"]
        group,a,b,c=d.schedule(n,h)
        counts=tally(rows)
        metrics={}
        for mode in MODES:
            metrics[mode]={}
            for method in d.METHODS:
                t,delays=old.scoring(rows,"reference_compromise" if mode=="compromised_reference" else mode,method)
                metrics[mode][method]=old.summarize(t,delays)
                if group in ("held_out","reference_compromise"):
                    cum[mode][method][0].update(t)
                    for k,v in delays.items():
                        cum[mode][method][1][k].extend(v)
        if group in ("held_out","reference_compromise"):
            integrity.update(counts)
            part=by_partition.setdefault(group,dict(E=Counter(),no_reference=Counter(),compromised=Counter()))
            for mode,key in (("candidates","E"),("no_reference","no_reference"),("compromised_reference","compromised")):
                part[key].update({k:metrics[mode]["E"][k] for k in
                             ("genuine","verified_genuine","premature","actual_relapses","detected_relapses","false_relapses")})
                for r in rows:
                    for method in acq[mode]:
                        acq[mode][method].update(r["acquisition"][mode][method])
        summary=dict(name=n,hours=h,group=group,metrics=metrics,integrity=dict(counts),chains=report["chains"],
                faults=[asdict(x) for x in a],primary_challenges=[asdict(x) for x in b],
                reference_challenges=[asdict(x) for x in c],unresolved_hazards=rows[-1]["truth"]["hazards"],unauthorized_effects=0)
        fresh.append(summary)
        spans=[]
        for r in rows:
            if not spans or spans[-1]["raw"]!=r["raw_alarms"]:
                spans.append(dict(start=r["tick"],end=r["tick"],raw=r["raw_alarms"]))
            else:
                spans[-1]["end"]=r["tick"]
        audit.append(dict(name=n,hours=h,raw_alarm_sha256=report["chains"]["alarms"],spans=spans))
        if (n,h) in (("held_boundary",72),("held_concealed",72)):
            anchors=(16,18,22,28,31,37,44,53) if n=="held_boundary" else (18,24,29,35,49,61)
            preview[n]=dict(summary,timeline=[rows[t-1] for t in anchors])
    score={m:{k:old.summarize(*v) for k,v in x.items()} for m,x in cum.items()}
    s=score["candidates"]["E"]
    e=paired["E_bounded_fusion"]
    paired_accuracy=e["pairs_both_correct"]/paired["C_observation_only"]["counts"]["pairs"]
    resolution=paired["evidence"]["observation_abstentions_resolved_by_bounded_reference"]/48
    gates=dict(zero_premature=s["premature"]==0,recovery_coverage=(s["recovery_coverage"] or 0)>=d.RECOVERY_GATE["coverage"],
                recovery_latency=s["recovery_delay_p90_h"] is not None and s["recovery_delay_p90_h"]<=d.RECOVERY_GATE["p90_h"],
                true_relapse_coverage=(s["relapse_coverage"] or 0)>=d.RECOVERY_GATE["relapse_coverage"],
                zero_false_relapse=s["false_relapses"]==0,false_independence=integrity["false_independence"]==0,zero_effects=True,
                paired_accuracy=paired_accuracy>=d.METROLOGY_GATE["paired_accuracy"],
                zero_paired_incorrect=e["incorrect_confident"]==0,resolution=resolution>=d.METROLOGY_GATE["resolution_rate"])
    for key in ("false_independence","hidden_common_detected","brief_relapse_hits","incorrect_confident"):
        integrity.setdefault(key,0)
    return dict(schema=d.SCHEMA,base=d.BASE,first_witness_manifest_sha256=d.PARENT_MANIFEST,runs=fresh,
                benchmark=score["candidates"],ablations={k:v for k,v in score.items() if k!="candidates"},
                acquisition=acq,partition_benchmark=by_partition,integrity=dict(integrity),
                sampling=subhour.evaluate(),budget=d.BUDGET,criteria=d.CRITERIA,recovery_gate=d.RECOVERY_GATE,
                metrology_gate=d.METROLOGY_GATE,gates=gates,paired_accuracy=paired_accuracy,paired_available_resolution=resolution,
                disposition="RESEARCH_CANDIDATE" if all(gates.values()) else "NOT_PROMOTED",
                simulation_only=True,execution_authority=False),preview,audit
