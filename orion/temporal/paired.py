"""Blinded order ambiguity controls with declared interval-only visibility."""

def classify(view):
    if view["first"][1]<view["second"][0]:
        return "first_before_second"
    if view["second"][1]<view["first"][0]:
        return "second_before_first"
    return "unknown"


def lab():
    pairs=[]
    for family in ("available_disjoint","unavailable","common_mode","wide_overlap"):
        for seed in range(1,13):
            t=seed*29+50
            # Evaluator's controlled nuisance: two worlds with opposite latent event order.
            # The primary record is shared within every pair; the reference channel may resolve it.
            a=dict(first=[t-9,t+9],second=[t-9,t+9])
            views=[]
            for delta in (-1,1):
                b=a
                truth="first_before_second" if delta<0 else "second_before_first"
                if family=="available_disjoint":
                    first,second=t+delta*4,t-delta*4
                    b=dict(first=[first-1,first+1],second=[second-1,second+1])
                if family=="wide_overlap":
                    first,second=t+delta*2,t-delta*2
                    b=dict(first=[first-3,first+3],second=[second-3,second+3])
                # No synthetic independence credit for a registry-declared shared clock.
                # Missing and common-mode sources fall back to the same observable.
                views.append(dict(truth=truth,baseline=a,candidate=b))
            pairs.append(dict(group=family,worlds=views))
    both=resolved=wrong=0
    results=[]
    for p in pairs:
        r=[]
        for w in p["worlds"]:
            candidate=classify(w["candidate"])
            r.append(dict(w,result=candidate,baseline_result=classify(w["baseline"])))
            resolved+=candidate!="unknown"
            wrong+=candidate!="unknown" and candidate!=w["truth"]
        both+=all(x["truth"]==x["result"] for x in r)
        results.append(dict(group=p["group"],worlds=r))
    return dict(total_pairs=len(pairs),both_correct=both,resolved_worlds=resolved,
                incorrect_confident=wrong,reference_available_worlds=48,
                accuracy_percent=100*both//len(pairs),resolution_percent=100*resolved//48,pairs=results)
