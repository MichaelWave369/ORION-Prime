"""Bounded, deterministic witness dependency closure.

Topology is not authentication. Callers are responsible for validating
witness identities, metadata, and completeness of the supplied dependencies.
"""

SCHEMA = "orion.witness.graph.v1"
MAX_NODES = 64
MAX_WITNESSES = 12


class _Cycle(ValueError):
    pass


def _result(status, reason, closure=(), selected=(), shared=()):
    return dict(schema=SCHEMA, status=status, reason=reason, closure_masks=list(closure),
                witness_masks=list(selected), shared_pairs=list(shared), simulation_only=True,
                execution_authority=False)


def evaluate_graph(*, parents, witnesses):
    """Find inclusive ancestor masks and pairwise intersections, in row order.

    Parent rows are bitmasks over graph node indexes. Witnesses are node
    indexes in caller order; repetitions are retained but always correlate.
    Validate the entire graph, including components with no witness.
    """
    if type(parents) not in (list, tuple) or type(witnesses) not in (list, tuple):
        return _result("REFUSED", "invalid_input")
    n = len(parents)
    if (n > MAX_NODES or len(witnesses) > MAX_WITNESSES
            or any(type(mask) is not int or not 0 <= mask < 1 << n for mask in parents)
            or any(type(node) is not int or not 0 <= node < n for node in witnesses)):
        return _result("REFUSED", "invalid_input")

    # Zero is the memo sentinel: every computed inclusive mask is nonzero.
    closure = [0] * n

    def visit(node, visiting):
        own = 1 << node
        if visiting & own:
            raise _Cycle
        if closure[node]:
            return closure[node]
        found = own
        bits = parents[node]
        while bits:
            low = bits & -bits
            bits ^= low
            found |= visit(low.bit_length() - 1, visiting | own)
        closure[node] = found
        return found

    try:
        for node in range(n):
            visit(node, 0)
    except _Cycle:
        return _result("REFUSED", "cycle")
    selected = [closure[node] for node in witnesses]
    shared = [[a, b] for a in range(len(selected)) for b in range(a + 1, len(selected))
              if selected[a] & selected[b]]
    return _result("VALID", "ok", closure, selected, shared)
