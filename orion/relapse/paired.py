"""Blinded controlled episode pairs, contexts not passed to decision logic."""
from random import Random
from .binding import associate_intervals

def classify(view):
    before,after=view["negative"]
    candidate=view["witness"]
    if candidate is None or view["independence"]!="DISCLOSED_DISJOINT":
        return "UNKNOWN"
    ordered=associate_intervals(candidate["span"],[before[1]+1,after[0]-1])["relation"]
    if ordered!="WITHIN":
        return "UNKNOWN"
    if candidate["healthy"] and candidate["proven_clear_span"]:
        return "RECURRENCE"
    if not candidate["healthy"] and candidate["proven_clear_span"]:
        return "CONTINUATION"
    return "UNKNOWN"

def lab():
    rng=Random(606333)
    result=[]
    total=dict(pairs=0,pairs_correct=0,eligible_worlds=0,resolved_eligible=0,ambiguous_worlds=0,
               abstained_ambiguous=0,confident_wrong=0,exact_primary_pairs=0)
    for group in ("resolved","overlapping","missing","shared","equivalent"):
        for _ in range(10):
            t=rng.randrange(30,16000)
            weak=dict(negative=[[t,t+3],[t+70,t+74]],witness=None,independence="UNKNOWN")
            worlds=[]
            for label in ("RECURRENCE","CONTINUATION"):
                span=[t+19,t+27] if group!="overlapping" else [t+1,t+7]
                witness=dict(span=span,healthy=label=="RECURRENCE",proven_clear_span=True)
                if group in ("missing","equivalent"):
                    witness=None
                phases=[dict(start=t,end=t+12),dict(start=t+68,end=t+80)] if label=="RECURRENCE" else [
                    dict(start=t,end=t+80)]
                view=dict(weak,witness=witness,independence="SHARED" if group=="shared" else "DISCLOSED_DISJOINT")
                actual=classify(view)
                worlds.append(dict(primary=weak,candidate=view,result=actual,truth=label,physical_intervals=phases))
                total["eligible_worlds"]+=group in ("resolved","overlapping")
                total["resolved_eligible"]+=group in ("resolved","overlapping") and actual!="UNKNOWN"
                total["ambiguous_worlds"]+=group!="resolved"
                total["abstained_ambiguous"]+=group!="resolved" and actual=="UNKNOWN"
                total["confident_wrong"]+=actual!="UNKNOWN" and actual!=label
            total["pairs"]+=1
            total["exact_primary_pairs"]+=worlds[0]["primary"]==worlds[1]["primary"]
            total["pairs_correct"]+=all(x["result"]==x["truth"] for x in worlds)
            result.append(dict(partition=group,worlds=worlds))
    return dict(schema="orion.first-relapse-association.paired.v1",summary=total,pairs=result)
