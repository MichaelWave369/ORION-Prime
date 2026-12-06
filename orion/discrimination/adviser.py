"""Finite hypotheses and cost-limited measurement selection (fictional, read-only)."""
from . import design as d
from .native import rank_candidates

AMBIGUOUS = ("healthy","hazard")
FIXED = ("alternate_principle","reserve_estimate")
PREFERENCE = {
    "thermal":("remote_spatial","thermal","alternate_principle"),
    "atmosphere":("remote_spatial","mass_balance","alternate_principle"),
    "power":("reserve_estimate","energy_flow","alternate_principle"),
    "water":("mass_balance","reserve_estimate","alternate_principle"),
    "ecosystem":("alternate_principle","equipment_response","remote_spatial"),
}
HEALTH = ("freshness","consistency","guardian")


def _qualified(tick,record):
    return (record.get("observed_tick")==tick and record.get("status")=="available"
            and record.get("quality") in ("nominal","valid","healthy","ok","modeled")
            and record.get("trust") not in ("unverified","unknown","rejected","invalid"))


def _health(primary):
    return all(primary.get(c,{}).get("value") is True for c in HEALTH)


def _root_evidence(primary):
    votes=[k for k in ("equipment","environment","reserves","damage","dependents")
           if primary.get(k,{}).get("value") is False]
    order=[set(primary[k]["sources"]+primary[k]["dependencies"]) for k in votes]
    return any(a and b and not a&b for i,a in enumerate(order) for b in order[i+1:])


def assess(tick,family,primary,refs,mode,credits,watch):
    """Assess from observation only. Never accepts labels, a schedule, or a plant."""
    healthy_path=_health(primary)
    primary_hazard=healthy_path and _root_evidence(primary)
    names=PREFERENCE[family]
    options=list(dict.fromkeys(names+FIXED))
    scores=[]
    for k in options:
        r=refs.get(k,{})
        scores.append(dict(separation=3 if k==names[0] else 2 if k in names else 1,
                           available=_qualified(tick,r) and r["cost"]<=credits,
                           cost=r.get("cost",0),latency=r.get("latency",0),
                           dependency=len(set(r.get("dependencies",[]))&set(
                               refs.get("thermal",{}).get("dependencies",[]))),
                           critical=family!="ecosystem"))
    choice=rank_candidates(scores)
    if mode=="fixed":
        acquired=list(FIXED)
    elif mode=="bounded" and watch and choice["selected_index"] is not None:
        ordered=choice["ranking"]
        acquired=[options[ordered[0]]]
        remaining=credits-refs[acquired[0]]["cost"]
        for j in ordered[1:]:
            k=options[j]
            if refs[k]["cost"]<=remaining and not set(refs[k]["dependencies"])&set(refs[acquired[0]]["dependencies"]):
                acquired.append(k)
                break
    else:
        acquired=[]
    charge=sum(refs[k]["cost"] for k in acquired)
    supports=[]
    for k in acquired:
        r=refs[k]
        if not _qualified(tick,r) or r["value"] is None:
            continue
        lo=max(0,abs(r["value"])-r["uncertainty"])
        hi=abs(r["value"])+r["uncertainty"]
        if lo>=d.FAULT_THRESHOLD:
            supports.append("hazard")
        elif hi<=d.QUIET_THRESHOLD:
            supports.append("healthy")
    conflict=("hazard" in supports and "healthy" in supports) or (primary_hazard and "healthy" in supports)
    hypothesis=AMBIGUOUS
    if healthy_path and not conflict:
        if primary_hazard or "hazard" in supports:
            hypothesis=("hazard",)
        elif "healthy" in supports:
            hypothesis=("healthy",)
    return dict(hypotheses=list(hypothesis), status="RESOLVED" if len(hypothesis)==1 else
                "CONFLICT" if conflict else "AMBIGUOUS", acquired=acquired,chosen=acquired[0] if acquired else None,
                cost=charge, plausible_gain_bits=1 if acquired else 0,
                resolved_from_reference=len(hypothesis)==1 and bool(supports) and not primary_hazard,
                selection_reason=choice["reason"], candidates=options, independent_primary_negative=primary_hazard,
                verified_reference_count=len(supports),execution_authority=False)
