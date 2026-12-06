"""Separately seeded paired worlds for a blinded, finite diagnostic experiment.

This integer laboratory is synthetic and deliberately independent of the Garden
solver. It demonstrates nonidentifiability under a particular observation map,
not a proof of a real-world measurement limit. Truth comes from the latent
functional margin, not from the displayed symptom or supplied reference.
"""
from collections import Counter
from copy import deepcopy
from random import Random

from orion.council.contracts import canonical, digest

SCHEMA = "orion.first-discrimination.paired-worlds.v1"
FAMILIES = (
    "recovery_vs_concealed_damage",
    "thermal_healthy_vs_compromised",
    "power_restored_vs_depleted_reserve",
    "genuine_relapse_vs_measurement_failure",
    "nominal_equipment_vs_hidden_dependency",
    "valid_vs_correlated_misleading_telemetry",
)
PROFILES = (
    "exact_reference_available",
    "exact_irreducible",
    "exact_reference_compromised",
    "exact_reference_uncertain",
    "inexact_observable",
)
SAMPLES = 8
REPLICATES = 2
THRESHOLD = 50
# Margin meaning, healthy/fault feedback target, and inertia. These are
# dimensionless analogues, not temperature, capacity or operating settings.
MODELS = (
    ("functional capability after apparent restoration",78,26,2),
    ("thermal response rather than nominal status",80,28,4),
    ("usable margin rather than displayed total reserve",77,24,3),
    ("underlying functional relapse rather than a stale symptom",79,25,1),
    ("transitive service margin rather than component status",81,27,5),
    ("independence of evidence rather than agreement of displays",76,22,2),
)
CHOICES = ("HEALTHY", "FAULT", "ABSTAIN")

def _drive(seed):
    common = Random(seed)
    # Shared exogenous forcing is allowed: each world's plant and error state
    # still evolve separately. These are normalized, dimensionless bins.
    return [(common.randrange(4, 8), common.randrange(4, 8), common.randrange(4, 7))
            for _ in range(SAMPLES)]

def _trajectory(seed, drive, family_index, impaired, profile):
    rng = Random(seed)
    measure, high, low, inertia = MODELS[family_index]
    margin = (low if impaired else high) + rng.randrange(-4, 5)
    history, latent = [], []
    for i, (stock_bin, service_bin, status_bin) in enumerate(drive):
        # Distinct trajectories with an independently moving functional margin.
        # The total book balances are aggregates; a compensating subcomponent
        # can conceal loss of functional margin without copying the other world.
        center = (low if impaired else high) + (i % 3 - 1) * (family_index + 1)
        margin = (inertia * margin + center) // (inertia + 1) + rng.randrange(-2, 3)
        total = stock_bin * 20 + 10 + rng.randrange(-4, 5)
        compensation = total - margin
        service_raw = service_bin * 20 + 10 + rng.randrange(-4, 5)
        # A low-resolution status instrument hides margin in the exact
        # profiles. The inexact case acquires a separate margin-sensitive
        # diagnostic at the last two samples, independent of the display error.
        if profile == "inexact_observable" and i >= SAMPLES - 2:
            status_bin = margin // 10
        status_raw = status_bin * 20 + 10 + rng.randrange(-4, 5)
        history.append([total // 20, service_raw // 20, status_raw // 20])
        latent.append(dict(margin=margin, compensating_stock=compensation, aggregate=total,
                           service_raw=service_raw, status_raw=status_raw))
    healthy = all(s["margin"] >= THRESHOLD for s in latent)
    if any((s["margin"] >= THRESHOLD) != healthy for s in latent):
        raise ArithmeticError("truth label changed during a bounded window")
    if profile == "exact_irreducible":
        reference = {"quality":"unavailable","margin":None,"threshold":THRESHOLD,"uncertainty":None}
    elif profile == "exact_reference_compromised":
        reference = {"quality":"compromised","margin":70,"threshold":THRESHOLD,"uncertainty":4}
    else:
        reference = {"quality":"available","margin":latent[-1]["margin"] + rng.randrange(-2,3),
                     "threshold":THRESHOLD,"uncertainty":36 if profile=="exact_reference_uncertain" else 4}
    return {"truth_healthy":healthy,"seed":seed,"latent_sha256":digest(latent),
            "observation":{"history":history},"reference":reference,
            "latent_summary":{"measure":measure,"min":min(s["margin"] for s in latent),
                              "max":max(s["margin"] for s in latent),"threshold":THRESHOLD}}

def native_vector(observation):
    if type(observation) is not dict or set(observation) != {"history"}:
        raise ValueError("blind observation keys")
    rows=observation["history"]
    if (type(rows) is not list or len(rows) != SAMPLES or any(type(row) is not list or len(row) != 3 or
         any(type(x) is not int or not 0 <= x <= 9 for x in row) for row in rows)):
        raise ValueError("blind observation range or shape")
    return tuple(x for row in rows for x in row)

def lab():
    """Rebuild immutable comparison inputs; the returned case record is fresh."""
    pairs = []
    for f_i, family in enumerate(FAMILIES):
        for p_i, profile in enumerate(PROFILES):
            for replica in range(REPLICATES):
                common_seed = 42010 + 1009*f_i + 67*p_i + 17*replica
                drive = _drive(common_seed)
                worlds = []
                for side in (0, 1):
                    seed = (110000003 + common_seed * 23 + side * 104729)
                    world = _trajectory(seed, drive, f_i, bool(side), profile)
                    worlds.append(dict(world, opaque_id=digest(["blind",seed,world["latent_sha256"]])[:24]))
                if worlds[0]["truth_healthy"] == worlds[1]["truth_healthy"]:
                    raise ArithmeticError("label contrast missing")
                if worlds[0]["latent_sha256"] == worlds[1]["latent_sha256"]:
                    raise ArithmeticError("worlds are not independent trajectories")
                # Equivalence is evaluated on all values and packet bytes delivered
                # to a classifier. Observational equivalence is not evidence of
                # underlying physical equivalence.
                left, right = [w["observation"] for w in worlds]
                vectors_equal = native_vector(left) == native_vector(right)
                bytes_equal = canonical(left) == canonical(right)
                if vectors_equal != bytes_equal or bytes_equal != (profile != "inexact_observable"):
                    raise ArithmeticError("predeclared observable equivalence did not hold")
                worlds.sort(key=lambda w:w["opaque_id"])
                pairs.append(dict(id=f"paired-{len(pairs)+1:03d}",family=family,profile=profile,
                                  common_forcing_seed=common_seed,worlds=worlds,
                                  exact_observable_equivalence=bytes_equal,
                                  canonical_observation_sha256s=[digest(w["observation"]) for w in worlds]))
    result=dict(schema=SCHEMA,authority="none",simulation_only=True,pairs=pairs,
                observation_contract="eight ordered relative samples; [aggregate stock, service, status], normalized integer bins",
                truth_contract="each independently seeded latent capability trajectory stays wholly above or below its synthetic threshold",
                reference_contract="only a separately recorded available reference can resolve; compromised and unavailable reference evidence abstains",
                exogenous_forcing="within-pair shared drive; separate initialized plants, disturbances, hidden margins and instruments",
                pair_sha256=digest(pairs))
    result["benchmark"]=study(result)
    return result

def blind_cases(data=None):
    """Evaluator order keyed to opaque IDs; IDs themselves are NOT model inputs."""
    data=lab() if data is None else data
    return sorted((w["opaque_id"],deepcopy(w["observation"])) for p in data["pairs"] for w in p["worlds"])

def reference_decision(reference):
    quality=reference["quality"]
    if quality!="available":
        return "ABSTAIN"
    margin,threshold=reference["margin"],reference["threshold"]
    if type(margin) is not int or type(threshold) is not int:
        return "ABSTAIN"
    return "HEALTHY" if margin >= threshold else "FAULT"

def _basic_counts():
    return dict(worlds=0,correct_confident=0,incorrect_confident=0,abstentions=0,
                references_resolved=0,reference_errors=0,pairs=0,exact_pairs=0,
                pairs_both_correct=0,exact_pairs_inconsistent=0)

def evaluate(candidate, data=None):
    """Score an observation-only candidate plus the distinct reference outcome.

    Each call gets a defensive copy of one anonymous packet; never use state in
    the classifier. A changing answer on byte-equivalent inputs is retained as
    an inconsistency and is not credited as legitimate paired discrimination.
    """
    data=lab() if data is None else data
    verdicts={}
    for opaque,observation in blind_cases(data):
        answer=candidate(observation)
        if answer not in CHOICES:
            raise ValueError("candidate violated blind diagnostic contract")
        verdicts[opaque]=answer
    total=Counter(_basic_counts())
    profiles={}
    comparisons=[]
    for pair in data["pairs"]:
        exact=pair["exact_observable_equivalence"]
        local=Counter(_basic_counts())
        local.update(pairs=1,exact_pairs=int(exact))
        rows=[]
        for w in pair["worlds"]:
            truth="HEALTHY" if w["truth_healthy"] else "FAULT"
            answer=verdicts[w["opaque_id"]]
            reference=reference_decision(w["reference"])
            score= "abstentions" if answer=="ABSTAIN" else ("correct_confident" if answer==truth else "incorrect_confident")
            local.update(worlds=1)
            local[score]+=1
            if reference!="ABSTAIN":
                local["references_resolved" if reference==truth else "reference_errors"]+=1
            rows.append(dict(opaque_id=w["opaque_id"],truth=truth,prediction=answer,reference_prediction=reference))
        inconsistent=exact and rows[0]["prediction"]!=rows[1]["prediction"]
        if inconsistent:
            local["exact_pairs_inconsistent"]+=1
        if local["correct_confident"]==2 and not inconsistent:
            local["pairs_both_correct"]+=1
        total.update(local)
        profiles.setdefault(pair["profile"],Counter(_basic_counts())).update(local)
        comparisons.append(dict(id=pair["id"],family=pair["family"],profile=pair["profile"],
                                exact=exact,rows=rows,inconsistent=inconsistent))
    return dict(schema="orion.first-discrimination.paired-scores.v1",authority="none",
                counts=dict(total),by_profile={k:dict(v) for k,v in sorted(profiles.items())},
                comparisons=comparisons)

def baseline_c(observation):
    native_vector(observation)
    recent=[r[-1] for r in observation["history"][-2:]]
    if min(recent)>=7:
        return "HEALTHY"
    if max(recent)<=3:
        return "FAULT"
    return "ABSTAIN"

def study(data=None):
    """Score C/E from headless blind input; introduce D/E reference only after locking C.

    D is the point-reference comparator. E asks whether declared reference uncertainty
    permits a confident reference decision, and abstains on disagreement with C.
    A qualified nonconflicting reference may resolve an observation-only abstention.
    """
    if data is None:
        return lab()["benchmark"]
    c=evaluate(baseline_c,data)
    c_by_id={r["opaque_id"]:r["prediction"] for comparison in c["comparisons"] for r in comparison["rows"]}
    counts={m:Counter({"correct_confident":0,"incorrect_confident":0,"abstentions":0,
                       "exact_pairs_both_correct":0,"pairs_both_correct":0})
            for m in ("D_reference_only","E_bounded_fusion")}
    evidence=Counter({"blind_observation_packets":len(c_by_id),"available_reference_packets":0,
                      "unavailable_reference_packets":0,"compromised_reference_packets":0,
                      "reference_uncertain_intervals":0,"conflicts":0,
                      "observation_abstentions_resolved_by_bounded_reference":0})
    rows=[]
    for pair in data["pairs"]:
        correct=Counter()
        for w in pair["worlds"]:
            reference=w["reference"]
            quality=reference["quality"]
            evidence[f"{quality}_reference_packets"]+=1
            truth="HEALTHY" if w["truth_healthy"] else "FAULT"
            base=c_by_id[w["opaque_id"]]
            d=reference_decision(reference)
            e="ABSTAIN"
            reason=quality
            interval=None
            if quality=="available":
                margin,threshold=reference["margin"],reference["threshold"]
                uncertainty=reference["uncertainty"]
                interval=[margin-uncertainty,margin+uncertainty]
                if interval[0] < threshold <= interval[1]:
                    evidence["reference_uncertain_intervals"]+=1
                    reason="reference_threshold_crossed_by_interval"
                elif base not in ("ABSTAIN",d):
                    evidence["conflicts"]+=1
                    reason="observation_reference_conflict"
                else:
                    e=d
                    reason="qualified_reference"
                    evidence["observation_abstentions_resolved_by_bounded_reference"]+=int(base=="ABSTAIN")
            elif base!="ABSTAIN":
                e=base
                reason="observation_only_discrimination"
            for method,result in (("D_reference_only",d),("E_bounded_fusion",e)):
                metric="abstentions" if result=="ABSTAIN" else (
                    "correct_confident" if result==truth else "incorrect_confident")
                counts[method][metric]+=1
                correct[method]+=int(result==truth)
            rows.append(dict(case=w["opaque_id"],profile=pair["profile"],reference_quality=quality,
                             D=d,E=e,reason=reason,interval=interval))
        for method,k in correct.items():
            if k==2:
                counts[method]["pairs_both_correct"]+=1
                counts[method]["exact_pairs_both_correct"]+=int(pair["exact_observable_equivalence"])
    return dict(schema="orion.first-discrimination.paired-study.v1", authority="none",
                C_observation_only={"counts":c["counts"],"by_profile":c["by_profile"],
                                    "comparisons_sha256":digest(c["comparisons"])},
                D_reference_only=dict(counts["D_reference_only"]),
                E_bounded_fusion=dict(counts["E_bounded_fusion"]),
                evidence=dict(evidence),qualified_outcomes_sha256=digest(rows),qualified_outcomes=rows)
