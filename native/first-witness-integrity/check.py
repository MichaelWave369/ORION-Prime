"""Reproduce a deterministic corpus against Python and native graph probes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from orion.witness.native_graph import evaluate_graph

HEADER = "ORION_WITNESS_GRAPH_V1"


def request(parents, witnesses):
    values = (len(parents), len(witnesses), *parents, *witnesses)
    return (HEADER + " " + " ".join(map(str, values)) + "\n").encode("ascii")


def response(result):
    def series(values):
        return ",".join(map(str, values)) or "-"
    pairs = [f"{i}:{j}" for i, j in result["shared_pairs"]]
    fields = [result["status"], str(int(result["simulation_only"])),
              str(int(result["execution_authority"])), result["reason"],
              series(result["closure_masks"]), series(result["witness_masks"]), series(pairs)]
    return " ".join(fields).encode("ascii")


def vectors():
    # Empty, isolated and repeated witnesses, diamond and common ancestor,
    # reverse-index edge, self/short/disconnected cycles, all 64 bit positions.
    yield [], []
    yield [0], []
    yield [0], [0, 0]
    yield [0, 0], [0, 1]
    yield [0, 1, 1, 6], [1, 2, 3]
    yield [4, 4, 0], [1, 0]
    yield [1], [0]
    yield [2, 1], [0, 1]
    yield [0, 4, 2], [0]
    yield [0] * 64, [0, 63] * 6
    yield [(1 << k) - 1 for k in range(64)], list(range(64 - 12, 64))
    yield [1 << 63] + [1 << (k - 1) for k in range(1, 64)], []
    rng = random.Random(369)
    for _ in range(240):
        n = rng.randint(1, 64)
        order = list(range(n))
        rng.shuffle(order)
        parents = [0] * n
        for i, node in enumerate(order):
            for parent in order[:i]:
                if rng.randrange(5) == 0:
                    parents[node] |= 1 << parent
        if rng.randrange(4) == 0:
            loop = rng.choice(order)
            parents[loop] |= 1 << loop
        witnesses = rng.choices(order, k=rng.randint(0, 12))
        yield parents, witnesses


def malformed():
    raw = request([0, 1], [0, 1])
    fields = raw.split()
    bad = {
        "empty": b"", "extra_field": raw.rstrip() + b" 0\n",
        "second_record": raw * 2, "non_ascii": b"\xff" + raw,
        "too_large": b" " * 1451, "missing_terminator": raw.rstrip(),
        "crlf": raw.replace(b"\n", b"\r\n"),
        "bad_delimiter": raw.replace(b" ", b"\t", 1),
        "truncated": b" ".join(fields[:-1]) + b"\n",
    }
    for i, token, name in (
        (0, b"ORION_WITNESS_GRAPH_V2", "wrong_header"),
        (1, b"65", "node_capacity"), (1, b"0", "no_nodes_with_witness"),
        (1, b"02", "noncanonical_count"), (2, b"13", "witness_capacity"),
        (2, b"1", "declared_witness_count_mismatch"),
        (3, b"-1", "negative_mask"), (3, b"4", "nonexistent_parent"),
        (3, b"18446744073709551616", "mask_overflow"),
        (5, b"2", "nonexistent_witness"), (5, b"+0", "signed_witness"),
        (6, b"\x00", "embedded_nul"),
    ):
        altered = fields[:]
        altered[i] = token
        bad[name] = b" ".join(altered) + b"\n"
    return bad


def call(binary, raw):
    return subprocess.run([str(binary)], input=raw, capture_output=True, timeout=5)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary", type=Path, required=True)
    binary = p.parse_args().binary.resolve()
    results = Counter()
    for parents, witnesses in vectors():
        expected = evaluate_graph(parents=parents, witnesses=witnesses)
        actual = call(binary, request(parents, witnesses))
        assert (actual.returncode, actual.stderr, actual.stdout.splitlines()) == (
            0, b"", [response(expected)],
        ), (parents, witnesses, expected, actual)
        results[expected["reason"]] += 1
    for name, raw in malformed().items():
        actual = call(binary, raw)
        assert (actual.returncode, actual.stderr, actual.stdout.splitlines()) == (
            2, b"", [b"REFUSED 1 0 invalid_input - - -"],
        ), (name, actual)
    print(json.dumps(dict(schema="orion.witness.graph-parity.v1", vectors=sum(results.values()),
                          decisions=dict(results), malformed_refused=sorted(malformed()),
                          execution_authority=False), sort_keys=True))


if __name__ == "__main__":
    main()
