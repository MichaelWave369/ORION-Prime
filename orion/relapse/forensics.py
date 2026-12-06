"""Episode and gate reconstruction from the consumed Phase 12 clock study."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from orion.independence import campaign, design, observations

SCHEMA = "orion.first-relapse.clock-forensics.v1"
PIN = "a4a672c01b5a981cffaa0f6f0506aba4a816afc22813e276205bdfec210eea1e"
DEFAULT = Path(__file__).resolve().parents[2]/"docs/evidence/first-clock-independence"


def _data(bundle):
    d = DEFAULT if bundle is None else bundle
    def read(name, cap):
        if type(d) is dict:
            raw=d.get(name)
        else:
            with (Path(d)/name).open("rb") as f:
                raw=f.read(cap+1)
        if type(raw) is not bytes or not 0<len(raw)<=cap:
            raise ValueError(f"invalid retained artifact: {name}")
        return raw
    raw=read("manifest.json",16000)
    if sha256(raw).hexdigest()!=PIN:
        raise ValueError("Phase 12 manifest pin mismatch")
    manifest=json.loads(raw)
    data={}
    for name,spec in sorted(manifest["files"].items()):
        raw=read(name,spec["size"])
        if len(raw)!=spec["size"] or sha256(raw).hexdigest()!=spec["sha256"]:
            raise ValueError(f"retained bytes changed: {name}")
        data[name]=json.loads(raw)
    return manifest,data


def _match(claim,a,b):
    t=claim["second"]
    r=claim.get("interval")
    if not r:
        return a<=t<b
    lo,hi=[x-observations.RECEIVER_EPOCH for x in r]
    return a<=t<b+design.P["max_packet_age"] and lo<b and hi>=a


def replay_events(bundle=None):
    """Recompute episodes and compare all inherited replay chain heads per run."""
    _,data=_data(bundle)
    false=[]; brief=[]
    for saved in data["campaign.json"]["runs"]:
        if saved["partition"] not in ("held_out","compromise"):
            continue
        name,hours=saved["name"],saved["hours"]
        s=campaign.simulate(name,hours)
        if s["chains"]!=saved["chains"]:
            raise ValueError("frozen scenario chain mismatch")
        for family,tr in s["truth"].items():
            windows=[(a,b or s["stop_at"]+1) for a,b,recurrent in tr["events"] if recurrent]
            claims=[c for c in s["claims"]["E"] if c["family"]==family and c["kind"]=="relapse"]
            for a,b in windows:
                if family in design.CRITICAL and b-a<=900:
                    brief.append(dict(scenario=name,hours=hours,family=family,window=[a,b],
                                       claimed_at=[c["second"] for c in claims if _match(c,a,b)]))
            for c in claims:
                if not any(_match(c,a,b) for a,b in windows):
                    false.append(dict(scenario=name,hours=hours,claim=c,oracle_recurrences=windows))
    if len(false)!=4 or len(brief)!=5 or sum(bool(r["claimed_at"]) for r in brief)!=1:
        raise ValueError("historical relativity episode totals did not reconcile")
    out=dict(false_relapses_E=false,brief_recurrences_E=brief)
    if out!=EVENT_CASES:
        raise ValueError("frozen case replay disagrees with reconstructed index")
    return out


def _rate(n,d):
    if d<=0:
        raise ValueError("retained denominator missing")
    return 100*n//d


def reconstruct(bundle=None):
    manifest,data=_data(bundle)
    p=data["campaign.json"]
    cfg=p["thresholds"]
    if p["schema"]!=design.SCHEMA or cfg!=design.G:
        raise ValueError("historical scorer identity mismatch")
    arms={k:p["benchmark"][k] for k in "EF"}
    runs=[r for r in p["runs"] if r["partition"] in ("held_out","compromise")]
    failures={}
    for gate,num,den,limit in (
        ("true_relapse_coverage","relapse_hits","relapses","relapse_percent"),
        ("brief_critical_coverage","brief_hits","brief","brief_percent")):
        obs={}
        for k,b in arms.items():
            n,d=b[num],b[den]
            if any(sum(r["scores"][k][m] for r in runs)!=b[m] for m in (num,den)):
                raise ValueError("retained relapse aggregates disagree")
            obs[k]=dict(numerator=n,denominator=d,percent=_rate(n,d))
        failures[gate]=dict(kind="coverage",minimum_percent=cfg[limit],observed=obs)
    failures["zero_false_relapse"]=dict(kind="scorer_label_disagreement",max_count=0,
        observed={k:b["false_relapses"] for k,b in arms.items()},
        by_run=[dict(scenario=r["name"],hours=r["hours"],arms={k:r["scores"][k]["false_relapses"] for k in "EF"})
                for r in runs])
    for metric in ("onset_error","duration_error"):
        key=metric+"_p90_seconds"
        failures[metric]=dict(kind="matched_interval_error",max_seconds=cfg[metric+"_p90"],
            observed={k:{"p90_seconds":b[key],"matched_samples":b["timing_samples"][metric]} for k,b in arms.items()},
            by_run=[dict(scenario=r["name"],hours=r["hours"],arms={
                k:{"p90_seconds":r["scores"][k][key],"matched_samples":r["scores"][k]["timing_samples"][metric]}
                for k in "EF"}) for r in runs],
            p90_tied_exact_cases=TIMING_WITNESSES[metric],
            exact_event_attribution="P90_TIES_REPLAYED_MATCHED_CASES_NOT_CAUSAL_PROOF")
    f=p["dependence"]["F"]
    for gate,num,den,c in (("common_mode_diagnosis","common_mode_recognized","common_mode_evaluations","common_mode_percent"),
          ("true_independence","true_independence_recognized","nominal_evaluations","true_independence_percent"),
          ("unknown_abstention","unknown_abstentions","unknown_evaluations","unknown_abstention_percent")):
        failures[gate]=dict(kind="evidence_qualification",numerator=f[num],denominator=f[den],
                            percent=_rate(f[num],f[den]),minimum_percent=cfg[c],
                            by_run=[dict(scenario=r["name"],hours=r["hours"],
                               numerator=r["integrity"]["F"].get(num,0),
                               denominator=r["integrity"]["F"].get(den,0)) for r in runs])
    failures["false_temporal_corroboration"]=dict(kind="agreement_with_wrong_observed_label",max_count=0,
                                                 observed={k:p["dependence"][k].get("false_temporal",0) for k in "EF"})
    q=data["paired-worlds.json"]
    if q["summary"]!=p["paired"]:
        raise ValueError("historical paired summary mismatch")
    pairs=q["rows"]
    both=sum(all(w["result"]==w["truth"] for w in r["worlds"]) for r in pairs)
    stats=Counter()
    unresolved=[]
    for i,r in enumerate(pairs,1):
        stats[r["kind"]]+=1
        if not all(w["result"]==w["truth"] for w in r["worlds"]):
            unresolved.append(dict(ordinal=i,group=r["kind"],
                       outcomes=[{"truth":w["truth"],"result":w["result"],"view":w["view"]} for w in r["worlds"]]))
    summary=q["summary"]
    eligible=[w for r in pairs if r["kind"] in ("disjoint","overlap") for w in r["worlds"]]
    if (both!=summary["both_correct"] or len(pairs)!=summary["pairs"] or
        len(eligible)!=summary["eligible_worlds"] or
        sum(w["result"]!="UNKNOWN" for w in eligible)!=summary["resolved_eligible"]):
        raise ValueError("paired label evidence mismatch")
    failures["paired_accuracy"]=dict(kind="paired_order_discrimination",numerator=both,
        denominator=len(pairs),percent=_rate(both,len(pairs)),minimum_percent=cfg["paired_accuracy_percent"])
    failures["paired_resolution"]=dict(kind="available_reference_resolution",numerator=summary["resolved_eligible"],
        denominator=summary["eligible_worlds"],percent=_rate(summary["resolved_eligible"],summary["eligible_worlds"]),
        minimum_percent=cfg["paired_resolution_percent"])
    one,edge=p["numerics"]["results"][0],p["numerics"]["results"][-1]
    fields=("fast_hazard_episodes","fast_hazard_seconds_endpoint_weighted","fast_unmet")
    failures["numerical_convergence"]=dict(kind="solver_duration_disagreement",
        one_second={k:one[k] for k in fields},edge_aware={k:edge[k] for k in fields},duration_tolerance_seconds=2,
        duration_gap_seconds=abs(one[fields[1]]-edge[fields[1]]))
    if set(failures)!={k for k,v in p["gates"].items() if not v} or len(failures)!=12:
        raise ValueError("expected all twelve prior gate failures")
    for k,v in failures.items():
        if ("percent" in v and not v["percent"]<v["minimum_percent"]
                or k in ("true_relapse_coverage","brief_critical_coverage") and
                   not any(x["percent"]<v["minimum_percent"] for x in v["observed"].values())
                or "max_seconds" in v and not any(x["p90_seconds"]>v["max_seconds"] for x in v["observed"].values())
                or "max_count" in v and not any(x>v["max_count"] for x in v["observed"].values())):
            raise ValueError(f"observed evidence does not establish prior failure: {k}")
    return dict(schema=SCHEMA,simulation_only=True,execution_authority=False,
        usage="consumed_regression_not_new_holdout",prior_manifest_sha256=PIN,
        prior_campaign_sha256=manifest["files"]["campaign.json"]["sha256"],prior_gates=p["gates"],
        failures=failures,paired_regressions=dict(groups=dict(stats),unresolved=unresolved),
        event_cases=EVENT_CASES,
        evidence_limits=["Case matches depend on the frozen scorer and synthetic physical labels, not real-world authority.",
            "Timing values are retained aggregate percentiles, not a complete event attribution or causal proof.",
            "Exact case rows come from frozen-source replay and eight chain heads per scenario; invoke replay_events() to reproduce."])

_CASES = (
    ("held_short",14,25370,25375,[25375]),
    ("held_boundary",14,25267,25270,[]),
    ("held_common",14,25271,25275,[]),
    ("held_transport",14,25318,25325,[]),
    ("held_compound",18,25221,25225,[]),
)
EVENT_CASES = dict(
    brief_recurrences_E=[dict(scenario=n,hours=h,family="power",window=[a,b],claimed_at=hits)
                          for n,h,a,b,hits in _CASES],
    false_relapses_E=[dict(scenario=n,hours=h,oracle_recurrences=[(a,b)],
        claim=dict(second=26275,family="power",kind="relapse",interval=[26279,26283],
                   onset=[26219,26283],ending=None,duration=None,capture=None))
        for n,h,a,b,hits in _CASES if not hits])

TIMING_WITNESSES = {
    "onset_error":[
      dict(arm="E",seconds=60,scenario="held_common",hours=14,family="power",claim_second=48235,oracle_half_open=[48228,48320],reported=[48179,48243],coordinate="receiver_epoch"),
      dict(arm="E",seconds=60,scenario="held_transport",hours=14,family="power",claim_second=28255,oracle_half_open=[28192,28690],reported=[28199,28263],coordinate="receiver_epoch"),
      dict(arm="F",seconds=413,scenario="held_compound",hours=18,family="power",claim_second=28185,oracle_half_open=[28101,28600],reported=[27699,28193],coordinate="receiver_epoch")],
    "duration_error":[
      dict(arm="E",seconds=63,scenario="held_transport",hours=14,family="power",claim_second=48385,oracle_half_open=[48289,48380],reported=[81,154],coordinate="duration_seconds"),
      dict(arm="F",seconds=425,scenario="held_compound",hours=18,family="power",claim_second=28615,oracle_half_open=[28101,28600],reported=[401,924],coordinate="duration_seconds")],
}
