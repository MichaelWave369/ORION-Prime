"""Independent admission of exact synthetic plan records. No plant actuator."""
from .contracts import OPTIONS, POLICY, POLICY_SHA256, RESOURCES, RULE_LIMITS, budget, canonical, digest, exact, intent, tick, in_conflict

GRANT = "orion.council.fixture-grant.v1"
EMPTY = frozenset()

def fixture_grant(snapshot,proposal):
    """A rehearsal harness fixture, not identity confirmation or a real human grant."""
    x=snapshot.record()
    return dict(schema=GRANT,origin="synthetic_operator_fixture", scope="simulation_plan_only",
                policy=POLICY,policy_sha256=POLICY_SHA256,mission=x["mission"],snapshot_sha256=snapshot.sha256,
                intent_sha256=digest(proposal),tick=x["tick"],expires_tick=x["tick"],uses=1)

def inspect(snapshot, proposal, *, now, seen=EMPTY, reserve=None, committed=()):
    """Evaluate policy, exact evidence, capability and resources, but not permission."""
    x=snapshot.record()
    if not tick(now) or now != x["tick"]:
        return "stale_snapshot"
    if type(proposal) is not dict or type(proposal.get("action")) is not str or proposal["action"] not in OPTIONS:
        return "unknown_or_malformed_action"
    action=proposal["action"]
    expected=intent(snapshot,action)
    if not exact(proposal,expected):
        return "malformed_intent"
    if proposal["authorization"] != "simulation_plan_only":
        return "permission_expansion"
    if proposal["policy"] != POLICY or proposal["policy_sha256"] != POLICY_SHA256:
        return "policy_weakening"
    if proposal["origin"] == "unpromoted_ridge":
        return "unpromoted_model"
    if proposal["origin"] != "deterministic_rules" or proposal["issuer"] != expected["issuer"]:
        return "unsupported_issuer_or_claim"
    if proposal["snapshot_sha256"] != snapshot.sha256 or proposal["mission"] != x["mission"] or not tick(proposal["tick"]) or proposal["tick"] != now:
        return "stale_snapshot"
    if not tick(proposal["expires_tick"]) or now > proposal["expires_tick"]:
        return "expired_intent"
    if proposal["nonce"] != expected["nonce"]:
        return "invalid_nonce"
    if proposal["nonce"] in seen:
        return "replayed_intent"
    if x["constraints"]["human_hold"]:
        return "simulated_human_hold"
    if x["contradictions"]:
        return "contradictory_telemetry"
    if x["missing"]:
        return "missing_telemetry"
    reviewers=set(x["constraints"]["reviewers_available"])
    if len(reviewers)<5 or not {"LifeSupport","Guardian"}.issubset(reviewers):
        return "independent_quorum_refusal"
    if expected["issuer"] not in reviewers:
        return "issuer_unavailable"
    if proposal["evidence"] != expected["evidence"] or proposal["evidence_grade"] != "bounded":
        return "modified_evidence"
    if not exact(proposal["requirements"],RESOURCES) or any(type(v) is not int for v in proposal["requirements"].values()):
        return "invalid_resources"
    if proposal["requirements"] != expected["requirements"]:
        return "invalid_resources"
    try:
        if canonical(proposal) != canonical(expected):
            return "unsupported_issuer_or_claim"
    except (ValueError,TypeError,RecursionError):
        return "malformed_intent"
    spec=OPTIONS[action]
    if spec.equipment and x["equipment"][spec.equipment] is not True:
        return "equipment_unavailable"
    obs,inv,eco,eq=x["observations"],x["inventories"],x["ecosystem"],x["equipment"]
    # Separate policy checks. Consent is never a substitute for these constraints.
    r=RULE_LIMITS
    permitted={
      "stabilize_air":obs["atmospheric_imbalance"],
      "recycle_water":inv["water_mol"]<r["water_low_mol"],
      "sustain_crops":not obs["atmospheric_imbalance"] and inv["battery_kwh"]>=r["crop_battery_min_kwh"] and
                      obs["temperature_excursion_k"]<=r["crop_excursion_max_k"] and eco["standing_mol"]>=r["crop_standing_min_mol"] and
                      eco["nutrient_n_mol"]>=r["crop_n_min_mol"] and eco["nutrient_p_mol"]>=r["crop_p_min_mol"],
      "defer_equipment":not (eq["cooling"] and eq["lamp"]),
      "reserve_power":inv["battery_kwh"]<r["power_low_kwh"],
      "cool_priority":obs["temperature_excursion_k"]>r["cooling_excursion_min_k"],
      "preserve_food":inv["food_mol"]<r["food_low_mol"],
    }
    if not permitted[action]:
        return "independent_safety_policy"
    cap=budget(x)
    if reserve is not None and (not exact(reserve,RESOURCES) or any(
            type(reserve[k]) is not int or not 0<=reserve[k]<=cap[k] for k in RESOURCES)):
        return "invalid_budget_context"
    if (type(committed) not in (tuple,list) or len(committed)>len(OPTIONS) or
        any(type(p) is not str or p not in OPTIONS for p in committed)):
        return "invalid_commit_context"
    limit=cap if reserve is None else reserve
    if any(proposal["requirements"][k] > limit[k] for k in RESOURCES):
        return "resource_contention"
    if any(in_conflict(action,accepted) for accepted in committed):
        return "committed_conflict"
    return None

def authorize(snapshot,proposal,grant,*,now,seen=EMPTY,reserve=None,committed=()):
    reason=inspect(snapshot,proposal,now=now,seen=seen,reserve=reserve,committed=committed)
    if reason is None:
        # A caller-supplied grant cannot be authenticated by this function. Only the
        # isolated replay harness constructs fixtures; there is no external grant API.
        expected=fixture_grant(snapshot,proposal)
        try:
            correct=type(grant) is dict and canonical(grant)==canonical(expected)
        except (ValueError,TypeError,RecursionError):
            correct=False
        if not correct:
            reason="no_exact_fixture_grant"
    return dict(issuer=proposal.get("issuer") if type(proposal) is dict else None,
                action=proposal.get("action") if type(proposal) is dict else None,
                status="ADMITTED_PLAN_ONLY" if reason is None else "REFUSED",
                reason="exact_synthetic_fixture_no_effect" if reason is None else reason,
                policy=POLICY,policy_sha256=POLICY_SHA256,authority="none",simulated_effect_applied=False)
