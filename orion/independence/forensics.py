"""Independently re-evaluate Phase 11's retained metrics and identify evidence limits.

The consumed prior benchmark is a regression fixture, never a fresh holdout.
"""
import json
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import re

from orion.temporal import design, fixtures

SCHEMA = "orion.first-independent-time.temporal-forensics.v1"
PRIOR_MANIFEST_SHA256 = "2c615ebd19c3e8c03a92a78c7d9df201e0be060103aa1bbcb0654c537b8c2a31"
_FAILED = frozenset(("brief_critical","detection_latency","duration_error","false_independence",
                     "known_and_hidden_common_clock_detection","numerical_convergence","onset_error",
                     "paired_accuracy","paired_resolution","recovery_latency","zero_false_relapse"))
_KINDS = {
    "brief_critical":"discrimination_misses", "detection_latency":"matched_event_reporting_delay",
    "duration_error":"event_interval_disagreement", "false_independence":"false_witness_independence",
    "known_and_hidden_common_clock_detection":"common_mode_detection_coverage",
    "numerical_convergence":"solver_resolution_disagreement", "onset_error":"event_interval_disagreement",
    "paired_accuracy":"observational_ambiguity_and_reference_availability",
    "paired_resolution":"available_reference_resolution", "recovery_latency":"matched_claim_reporting_delay",
    "zero_false_relapse":"operational_label_disagreement",
}
_TIMING = {"recovery_latency":("latency","recovery_p90"),
           "detection_latency":("detection","detect_p90"),
           "onset_error":("onset_error","onset_p90"),
           "duration_error":("duration_error","duration_p90")}


def _read(directory,name,limit):
    with (directory/name).open("rb") as f:
        raw=f.read(limit+1)
    if not raw or len(raw)>limit:
        raise ValueError(f"forensic evidence size: {name}")
    return raw


def _manifest(bundle):
    directory=None if type(bundle) is dict else Path(bundle or
        Path(__file__).resolve().parents[2]/"docs/evidence/first-temporal-corroboration")
    get=(lambda name,limit:_read(directory,name,limit)) if directory is not None else (
        lambda name,limit:bundle.get(name))
    raw=get("manifest.json",16_384)
    if type(raw) is not bytes or sha256(raw).hexdigest()!=PRIOR_MANIFEST_SHA256:
        raise ValueError("phase 11 manifest pin mismatch")
    files=json.loads(raw)["files"]
    data={}
    for name,metadata in sorted(files.items()):
        if not re.fullmatch(r"[a-z0-9_-]+\.json",name):
            raise ValueError("invalid forensic evidence member")
        raw=get(name,metadata["size"])
        if (type(raw) is not bytes or len(raw)!=metadata["size"] or
                sha256(raw).hexdigest()!=metadata["sha256"]):
            raise ValueError(f"phase 11 retained bytes changed: {name}")
        data[name]=json.loads(raw)
    return data,files


def _percent(n,d):
    return 100*n//d if d else None


def _run_id(r):
    return dict(scenario=r["name"],hours=r["hours"])


def _metric_rows(runs, fields, keep=None):
    out=[]
    for r in runs:
        arms={}
        for arm in "EF":
            score=r["scores"][arm]
            if keep is None or keep(score):
                arms[arm]={k:score[k] for k in fields}
        if arms:
            out.append(dict(_run_id(r),arms=arms))
    return out


def _shape(sample):
    return tuple(tuple(sample[k]) for k in ("first","second"))


def _paired(paired):
    both=resolved=incorrect=available=0
    groups={}
    unknown=[]
    for i,case in enumerate(paired["pairs"],1):
        if len(case["worlds"])!=2:
            raise ValueError("paired-world artifact invalid")
        group=case["group"]
        worlds=case["worlds"]
        clean=group in ("available_disjoint","wide_overlap")
        available+=int(clean)*len(worlds)
        certain=sum(w["result"]!="unknown" for w in worlds)
        correct=sum(w["result"]!="unknown" and w["result"]==w["truth"] for w in worlds)
        attested_both=correct==len(worlds)
        both+=int(attested_both)
        resolved+=certain
        incorrect+=certain-correct
        counts=groups.setdefault(group,Counter())
        counts.update(dict(pairs=1,available_worlds=int(clean)*len(worlds),
                           correctly_resolved_pairs=int(attested_both),resolved_worlds=certain,
                           confident_incorrect=certain-correct))
        if not attested_both:
            unknown.append(dict(pair_ordinal=i, group=group,
                equivalent_baseline=_shape(worlds[0]["baseline"])==_shape(worlds[1]["baseline"]),
                candidate_intervals=[_shape(w["candidate"]) for w in worlds],
                labels=[w["truth"] for w in worlds],answers=[w["result"] for w in worlds]))
    metrics=dict(total_pairs=len(paired["pairs"]),both_correct=both,resolved_worlds=resolved,
                 incorrect_confident=incorrect,reference_available_worlds=available,
                 accuracy_percent=_percent(both,len(paired["pairs"])),
                 resolution_percent=_percent(resolved,available))
    if any(paired[k]!=v for k,v in metrics.items()):
        raise ValueError("pair counts disagree with retained labels")
    return metrics,groups,unknown


def _numeric(numerics):
    initial=fixtures.Plant().state
    failed=[]
    for h,record in sorted(numerics.items(),key=lambda item:int(item[0])):
        minute=record["runs"][0]
        comparison=record["comparisons"][0]
        if (minute["resolution"]!=1 or comparison["resolution"]!=5):
            raise ValueError("numerical comparison does not match frozen criterion")
        ex={}
        for field,error in sorted(comparison["absolute_end_stock_error"].items()):
            denom=max(1,minute["end_state"][field],initial[field])
            if Fraction(error,denom)>Fraction(1,20):
                ex[field]={"absolute_error":error,"comparison_scale":denom}
        absent=comparison["first_minute_model_hazard_absent_at_resolution"]
        if absent or ex:
            failed.append(dict(hours=int(h),resolution_min=5,missing_threshold_families=absent,
                               stock_drift_over_5_percent=ex))
    return not failed,failed


def _observed_minute_samples(bundle):
    """Retained preview rows, explicitly not an exhaustive event stream."""
    samples=[]
    for name in sorted(bundle):
        if not name.startswith("timeline-held_"):
            continue
        for run in bundle[name]["runs"]:
            for row in run["timeline"]:
                known=row["truth"]["timing_fixture"]
                for a in "EF":
                    advisory=row["advisory"].get(a,{})
                    last=row["truth"]["relapse"]
                    claims={f:advice.get("status","missing") for f,advice in advisory.items()
                            if advice.get("relapse") or (known not in ("none",None) and advice.get("event"))}
                    if last or claims:
                        samples.append(dict(file=name,scenario=run["name"],hours=run["hours"],
                           minute=row["minute"],arm=a,simulator_relapse_onsets=last,
                           asserted_or_challenged_family_status=claims,active_clock_fixture=known,
                           scope="selected minute only; scoring windows are not synchronous truth equality"))
    return samples


_REPLAY_BRIEF = (
    ("held_transients",72,"power",571,572,(573,),(573,)),
    ("held_boundary",72,"power",543,558,(),(552,)),
    ("held_common",72,"power",597,612,(608,),()),
    ("held_transients",369,"power",571,572,(573,),(573,)),
    ("held_transients",369,"power",9768,9769,(),()),
    ("held_common",369,"power",597,612,(608,),()),
    ("held_common",369,"power",9794,9809,(),()),
)
_REPLAY_FALSE = (
    ("held_boundary",72,"E","power",573,(586,588),((543,558),)),
    ("held_compound",720,"E","power",31793,(31806,31808),((9272,9422),(31306,31456))),
    ("held_compound",720,"F","power",31800,(31812,31814),((9272,9422),(31306,31456))),
)


def _within_scored_recurrence(claim,start,end):
    # Prior scorer evaluates the event in its receiver coordinate epoch.
    t=claim["minute"]
    capture=(claim.get("event") or {}).get("start_pair")
    return (start<=t<end if capture is None else
            start<=t<end+12 and capture[0]-16<end and capture[1]-16>=start)


def replay_event_cases(bundle=None):
    """Slow optional recreation of exact episode rows from six frozen run heads."""
    from orion.temporal import campaign

    contents,_=_manifest(bundle)
    keys={(n,h) for n,h,*_ in _REPLAY_BRIEF+_REPLAY_FALSE}
    brief,false=[],[]
    for retained in contents["campaign.json"]["runs"]:
        name,hours=retained["name"],retained["hours"]
        if (name,hours) not in keys:
            continue
        sim=campaign.simulate(name,hours)
        if sim["chains"]!=retained["chains"]:
            raise ValueError("frozen event reconstruction chain mismatch")
        for f,episodes in sim["truth_events"].items():
            windows=tuple((a,b or hours*60+1) for a,b,relapsed in episodes if relapsed)
            cs={a:[c for c in sim["claims"][a] if c["kind"]=="relapse" and c["family"]==f] for a in "EF"}
            for a,b in windows:
                if f in design.CRITICAL and b-a<=15:
                    hits=[tuple(c["minute"] for c in cs[arm] if _within_scored_recurrence(c,a,b)) for arm in "EF"]
                    brief.append((name,hours,f,a,b,*hits))
            for arm in "EF":
                for c in cs[arm]:
                    if not any(_within_scored_recurrence(c,a,b) for a,b in windows):
                        capture=(c.get("event") or {}).get("start_pair")
                        false.append((name,hours,arm,f,c["minute"],tuple(capture) if capture else None,windows))
    if tuple(brief)!=_REPLAY_BRIEF or tuple(false)!=_REPLAY_FALSE:
        raise ValueError("frozen event reconstruction disagrees with retained forensic rows")
    return dict(brief_critical=brief,false_relapses=false)


def _event_rows():
    return dict(
        brief_critical=[dict(scenario=n,hours=h,family=f,oracle_half_open=[a,b],
            matched_claim_minutes={"E":list(e),"F":list(g)}) for n,h,f,a,b,e,g in _REPLAY_BRIEF],
        false_relapses=[dict(scenario=n,hours=h,arm=arm,family=f,claim_minute=t,
            reported_capture_interval=cap,oracle_recurrence_windows=truth)
            for n,h,arm,f,t,cap,truth in _REPLAY_FALSE])

def reconstruct(bundle=None):
    contents,files=_manifest(bundle)
    original=contents["campaign.json"]
    restart=contents["restart.json"]
    if original["schema"]!=design.SCHEMA or original["gates_config"]!=design.GATES:
        raise ValueError("prior scorer schema or policy mismatch")
    e,f=(original["benchmark"][x] for x in "EF")
    cfg=original["gates_config"]
    obs=original["observation_cost"]
    integrity=original["integrity"]["F"]
    rows=[r for r in original["runs"] if r["partition"] in ("held_out","compromise")]
    for arm,total in (("E",e),("F",f)):
        for metric in ("brief_critical","brief_detected","genuine","verified","relapses",
                       "detected_relapses","false_relapses","physical_episodes","premature"):
            if sum(r["scores"][arm][metric] for r in rows)!=total[metric]:
                raise ValueError(f"retained run numerators disagree: {arm}/{metric}")
        for metric,n in total["timing_error_observations"].items():
            if sum(r["scores"][arm]["timing_error_observations"][metric] for r in rows)!=n:
                raise ValueError(f"retained run timing sample counts disagree: {arm}/{metric}")
    for metric in ("false_independence","common_mode_evaluations","common_mode_detected",
                   "uncertain_without_claim","uncertain"):
        if sum(r["integrity"]["F"].get(metric,0) for r in rows)!=integrity[metric]:
            raise ValueError(f"retained integrity denominators disagree: {metric}")
    pairs,groups,unknown=_paired(contents["paired-order.json"])
    if pairs!=original["paired"]:
        raise ValueError("prior paired campaign summary mismatch")
    common=_percent(integrity["common_mode_detected"],integrity["common_mode_evaluations"])
    ambiguous=_percent(integrity["uncertain_without_claim"],integrity["uncertain"])
    if common!=original["common_detection_percent"] or ambiguous!=original["ambiguity_abstention_percent"]:
        raise ValueError("prior integrity rates mismatch")
    good_num,num=_numeric(original["numerics"])
    def both(field,op,n):
        return all(i[field] is not None and op(i[field],n) for i in (e,f))
    def le(a,b):
        return a<=b
    def ge(a,b):
        return a>=b
    gates=dict(
        zero_premature=e["premature"]==f["premature"]==0,
        recovery_coverage=both("recovery_percent",ge,cfg["recovery_percent"]),
        relapse_coverage=both("relapse_percent",ge,cfg["relapse_percent"]),
        brief_critical=both("brief_percent",ge,cfg["brief_percent"]),
        zero_false_relapse=e["false_relapses"]==f["false_relapses"]==0,
        false_temporal_corroboration=integrity["false_temporal_corroboration"]==0,
        false_independence=integrity["false_independence"]==0,
        known_and_hidden_common_clock_detection=common is not None and common>=cfg["common_mode_percent"],
        ambiguity_abstention=ambiguous is not None and ambiguous>=cfg["ambiguity_abstention_percent"],
        observation_budget=all(obs[k]["window_peak"]<=cfg["budget_window"] for k in "EF") and
                           obs["E"]["credits"]<obs["D"]["credits"],
        paired_accuracy=pairs["accuracy_percent"]>=cfg["paired_accuracy_percent"],
        paired_resolution=pairs["resolution_percent"]>=cfg["paired_resolution_percent"],
        paired_zero_incorrect=pairs["incorrect_confident"]==0,
        numerical_convergence=good_num,
        mass_energy_accounting=all(not any(x["absolute_residual_max"].values())
            for record in original["numerics"].values() for x in record["runs"]),
        zero_effects=original["unauthorized_effects"]==0 and restart["external_effects"]==0,
        deterministic_replay=restart["all_cold_runs_match"],
    )
    results={}
    detail="Per-event samples underlying the aggregate percentile were not retained in the portable bundle."
    for k,(metric,threshold) in _TIMING.items():
        p90=metric+"_p90_minutes"
        gates[k]=both(p90,le,cfg[threshold])
        results[k]=dict(kind=_KINDS[k],limit=cfg[threshold],unit="minutes",
              observed={a:dict(p90=b[p90],matched_samples=b["timing_error_observations"][metric])
                        for a,b in (("E",e),("F",f))},
              by_run=[dict(_run_id(r),arms={a:dict(p90=r["scores"][a][p90],
                       matched_samples=r["scores"][a]["timing_error_observations"][metric]) for a in "EF"})
                       for r in rows if any(r["scores"][a][p90] is not None for a in "EF")],
              exact_event_attribution="UNKNOWN_UNRETAINED",limitation=detail)
    results["brief_critical"]=dict(kind=_KINDS["brief_critical"],limit_percent=cfg["brief_percent"],
         observed={a:dict(detected=b["brief_detected"],eligible=b["brief_critical"],percent=b["brief_percent"])
                   for a,b in (("E",e),("F",f))},
         by_run=_metric_rows(rows,("brief_critical","brief_detected","brief_percent"),lambda s:s["brief_critical"]>0),
         exact_event_attribution="PARTIAL_PREVIEWS_ONLY")
    results["zero_false_relapse"]=dict(kind=_KINDS["zero_false_relapse"],limit=0,
         observed={a:b["false_relapses"] for a,b in (("E",e),("F",f))},
         by_run=_metric_rows(rows,("false_relapses",),lambda s:s["false_relapses"]>0),
         exact_event_attribution="PARTIAL_PREVIEWS_ONLY")
    for k in ("false_independence","known_and_hidden_common_clock_detection"):
        results[k]=dict(kind=_KINDS[k],false_independence=integrity["false_independence"],
          recognized=integrity["common_mode_detected"],evaluated=integrity["common_mode_evaluations"],percent=common,
          limit=0 if k=="false_independence" else cfg["common_mode_percent"],
          by_run=[dict(_run_id(r),counts={key:r["integrity"]["F"].get(key,0)
                  for key in ("false_independence","common_mode_detected","common_mode_evaluations")})
                  for r in rows if r["integrity"]["F"].get("common_mode_evaluations",0)],
          exact_event_attribution="UNKNOWN_UNRETAINED")
    for k in ("paired_accuracy","paired_resolution"):
        results[k]=dict(kind=_KINDS[k],limit_percent=cfg[k+"_percent"],observed=pairs,
            unresolved_pair_ordinals=[p["pair_ordinal"] for p in unknown
                                      if k=="paired_accuracy" or p["group"]=="wide_overlap"])
    results["numerical_convergence"]=dict(kind=_KINDS["numerical_convergence"],failed_horizons=num)
    if gates!=original["gates"] or frozenset(k for k,v in gates.items() if not v)!=_FAILED:
        raise ValueError("Phase 11 gate reconstruction mismatch")
    return dict(schema=SCHEMA,simulation_only=True,execution_authority=False,
                use="consumed_regression_only",prior_manifest_sha256=PRIOR_MANIFEST_SHA256,
                prior_campaign_sha256=files["campaign.json"]["sha256"],
                prior_manifest_members=len(files),prior_gates=gates,prior_disposition=original["disposition"],
                failed_gate_count=len(_FAILED),failures=results,
                paired_regressions=dict(groups=groups,unresolved=unknown),
                exact_replayed_cases=_event_rows(),
                exact_replayed_case_scope="Optional replay_event_cases() reruns the frozen simulator and compares all seven chain heads per scenario. These episodes are derived from model labels, not hardware or authenticated evidence.",
                preview_minute_witnesses=_observed_minute_samples(contents),
                limits=["Run numerators and reported percentile samples are retained; global percentiles cannot be recomputed from run percentiles.",
                        "Preview rows do not exhaust full timelines or identify causal contributions.",
                        "Failure modes are evidence categories, not claims of verified mechanisms.",
                        "No previous outcomes are reused as Phase 12 held-out trials."])
