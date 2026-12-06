"""Fresh paired ambiguity lab: evaluator truth stays outside the read-only classifier."""
from random import Random

from . import clocks
from .observations import registry

SCHEMA="orion.first-clock-independence.paired.v1"

def assess(view):
    g=clocks.analyze_dependencies(registry(),view["roots"][0],view["roots"][1])
    if g["status"]!="DISJOINT_DISCLOSED":
        return "UNKNOWN"
    relation=clocks.pair_intervals(view["first"],view["second"])["relation"]
    if relation!="DISJOINT":
        return "UNKNOWN"
    return "FIRST" if view["first"][1]<view["second"][0] else "SECOND"

def lab():
    seeds=Random(686793)
    rows=[]
    count=dict(pairs=0,both_correct=0,eligible_worlds=0,resolved_eligible=0,
               confident_wrong=0,ambiguous_worlds=0,ambiguous_abstentions=0)
    for k in ("disjoint","overlap","unknown","shared","indistinguishable"):
        for i in range(12):
            t=seeds.randrange(300,8000)
            spread=seeds.randrange(6,12)
            base=dict(first=[t-spread,t+spread],second=[t-spread,t+spread],
                      roots=["primary","unattested"])
            a=[]
            for first in (True,False):
                truth="FIRST" if first else "SECOND"
                x,y=(t-4,t+4) if first else (t+4,t-4)
                roots=["primary",{"unknown":"unattested","shared":"shared"}.get(k,"reference")]
                if k=="indistinguishable":
                    x=y=t
                width=1 if k in ("disjoint","unknown","shared") else spread
                view=dict(first=[x-width,x+width],second=[y-width,y+width],roots=roots)
                result=assess(view)
                correct=result==truth
                count["eligible_worlds"]+=k in ("disjoint","overlap")
                count["resolved_eligible"]+=k in ("disjoint","overlap") and result!="UNKNOWN"
                count["ambiguous_worlds"]+=k in ("shared","unknown","indistinguishable")
                count["ambiguous_abstentions"]+=k in ("shared","unknown","indistinguishable") and result=="UNKNOWN"
                count["confident_wrong"]+=result!="UNKNOWN" and not correct
                a.append(dict(view=view,truth=truth,result=result,correct=correct))
            count["pairs"]+=1
            count["both_correct"]+=all(q["correct"] for q in a)
            rows.append(dict(kind=k,base=base,base_result=assess(base),worlds=a))
    return dict(schema=SCHEMA,summary=count,rows=rows)
