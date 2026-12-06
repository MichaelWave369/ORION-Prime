"""Bounded simulation-only reference ranking and equivalence.

The caller supplies a canonical observed integer projection and independently
established reference descriptors. Ranking uses *hypothetical* known-world
separation only. No truth label, measured reference value, action, access,
authentication, or authority is represented here.
"""

SCHEMA = "orion.discrimination.reference-rank.v1"
MAX_TOKENS = 1_024
MIN_TOKEN = -(1 << 63)
MAX_TOKEN = (1 << 63) - 1
MAX_CANDIDATES = 32
MAX_DESCRIPTOR = 1_000_000
_FIELDS = frozenset(("separation", "available", "cost", "latency", "dependency", "critical"))
_NUMERIC_FIELDS = ("separation", "cost", "latency", "dependency")


def _uint(value):
    return type(value) is int and 0 <= value <= MAX_DESCRIPTOR


def _encoded(value):
    return (type(value) in (tuple, list) and len(value) <= MAX_TOKENS
            and all(type(token) is int and MIN_TOKEN <= token <= MAX_TOKEN for token in value))


def equivalent(left, right):
    """Compare exact bounded, ordered integer projections. Invalid input is not equal.

    Empty vectors compare equal at this narrow primitive; callers decide
    whether a projection includes enough observed evidence to be meaningful.
    Only fields explicitly encoded by the caller are compared.
    """
    if not (_encoded(left) and _encoded(right)) or len(left) != len(right):
        return False
    return all(a == b for a, b in zip(left, right, strict=True))


def _result(status, reason, ranking=()):
    ranking = list(ranking)
    return dict(schema=SCHEMA, status=status, reason=reason, ranking=ranking,
                selected_index=ranking[0] if ranking else None, simulation_only=True,
                execution_authority=False)


def rank_candidates(candidates):
    """Rank eligible references without looking at measured results.

    Exclude unavailable references and zero hypothetical separation. First
    maximize separation (doubled for critical references), then minimize
    dependency risk, latency, and cost in that order. The caller provides
    canonical input order, which is the final deterministic tie-break.
    """
    if type(candidates) not in (tuple, list) or len(candidates) > MAX_CANDIDATES:
        return _result("REFUSED", "invalid_input")
    ranks = []
    for index, row in enumerate(candidates):
        if (type(row) is not dict or row.keys() != _FIELDS
                or type(row["available"]) is not bool or type(row["critical"]) is not bool
                or not all(_uint(row[field]) for field in _NUMERIC_FIELDS)):
            return _result("REFUSED", "invalid_input")
        if row["available"] and row["separation"] > 0:
            weighted = row["separation"] * (2 if row["critical"] else 1)
            ranks.append((-weighted, row["dependency"], row["latency"], row["cost"], index))
    if not ranks:
        return _result("ABSTAIN", "no_eligible_reference")
    return _result("SELECTED", "hypothetical_separation", [r[-1] for r in sorted(ranks)])
