"""Bounded, simulation-only recovery witness count and transition gate.

Each nonzero mask contains one or more domains of common origin. No two
witnesses with intersecting masks can both count toward the same gate. The
caller owns normalization, freshness, and transitive common-source policy;
the gate cannot authenticate claims or confer authority.
"""

SCHEMA = "orion.recovery.witness-gate.v1"
MAX_WITNESSES = 12
MAX_STREAK = 1_000_000
MAX_MASK = (1 << 64) - 1
_FIELDS = frozenset(("streak", "required_streak", "qualified", "witness_masks",
                     "min_independent"))


def _independent(masks, used=0):
    if not masks:
        return 0
    head, remaining = masks[0], masks[1:]
    if head & used:
        return _independent(remaining, used)
    with_head = 1 + _independent(remaining, used | head)
    if with_head == len(masks):
        return with_head
    return max(with_head, _independent(remaining, used))


def _int(value, lower, upper):
    return type(value) is int and lower <= value <= upper


def _result(state, independent_count, reason):
    return dict(schema=SCHEMA, state=state, independent_count=independent_count,
                reason=reason, simulation_only=True, execution_authority=False)


def gate(**request):
    """Compute exact maximum pairwise-disjoint count; never issue authority."""
    if request.keys() - {"min_independent"} != _FIELDS - {"min_independent"}:
        return _result("REFUSED", 0, "invalid_input")
    streak, required_streak = request["streak"], request["required_streak"]
    qualified, masks = request["qualified"], request["witness_masks"]
    minimum = request.get("min_independent", 2)
    if not (_int(streak, 0, MAX_STREAK) and _int(required_streak, 1, MAX_STREAK)
            and _int(minimum, 1, MAX_WITNESSES) and type(qualified) is bool
            and type(masks) in (tuple, list) and len(masks) <= MAX_WITNESSES
            and all(_int(mask, 1, MAX_MASK) for mask in masks)):
        return _result("REFUSED", 0, "invalid_input")

    count = _independent(tuple(masks))
    if not qualified:
        return _result("REFUSED", count, "evidence_unqualified")
    if count < minimum:
        return _result("WAIT", count, "insufficient_independent_witnesses")
    if streak < required_streak:
        return _result("WAIT", count, "streak_incomplete")
    return _result("VERIFIED", count, "recovery_witnessed")
