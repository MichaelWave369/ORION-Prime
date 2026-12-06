"""Compare bounded reference selection and exact observation vectors across runtimes."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from orion.discrimination.native import (MAX_DESCRIPTOR, MAX_TOKENS, MAX_TOKEN,
                                         MIN_TOKEN, equivalent, rank_candidates)

EQ = "ORION_OBSERVATION_EQ_V1"
RANK = "ORION_REFERENCE_RANK_V1"
ORDER = ("separation", "available", "cost", "latency", "dependency", "critical")


def _pack(header, values):
    return (header + " " + " ".join(str(int(value)) for value in values) + "\n").encode("ascii")


def eq_request(a, b):
    return _pack(EQ, (len(a), len(b), *a, *b))


def rank_request(rows):
    return _pack(RANK, (len(rows), *(row[key] for row in rows for key in ORDER)))


def rank_response(result):
    indexes = ",".join(map(str, result["ranking"])) or "-"
    return "{} {} {} {} {}".format(
        result["status"], int(result["simulation_only"]), int(result["execution_authority"]),
        result["reason"], indexes,
    ).encode("ascii")


def row(separation=3, available=True, cost=2, latency=1, dependency=0, critical=False):
    return dict(zip(ORDER, (separation, available, cost, latency, dependency, critical), strict=True))


def rank_vectors():
    yield []
    yield [row(0), row(3, available=False)]
    yield [row(1, critical=True), row(2), row(2)]
    yield [row(MAX_DESCRIPTOR, critical=i % 2 == 0, dependency=i % 5,
               latency=MAX_DESCRIPTOR - i, cost=i) for i in range(32)]
    # Exhaust independent quality/availability/tie axes against a fixed proposal.
    for s, a, c, l, d, k in product((0, 1, 2, 3), (True, False), (0, 2, 3),
                                     (0, 1, 2), (0, 1), (True, False)):
        yield [row(), row(s, a, c, l, d, k), row()]
    rng = random.Random(369)
    for _ in range(90):
        yield [row(rng.randrange(10), rng.choice((True, False)), rng.randrange(5),
                   rng.randrange(5), rng.randrange(5), rng.choice((True, False)))
               for _ in range(rng.randrange(33))]


def eq_vectors():
    yield [], []
    yield [], [0]
    yield [0], [0]
    yield [MIN_TOKEN, MAX_TOKEN], [MIN_TOKEN, MAX_TOKEN]
    yield [MIN_TOKEN, MAX_TOKEN], [MAX_TOKEN, MIN_TOKEN]
    yield [MIN_TOKEN] * MAX_TOKENS, [MIN_TOKEN] * MAX_TOKENS
    yield [MAX_TOKEN] * MAX_TOKENS, [MAX_TOKEN] * (MAX_TOKENS - 1) + [0]
    rng = random.Random(369)
    for i in range(120):
        a = [rng.randint(MIN_TOKEN, MAX_TOKEN) for _ in range(16)]
        b = a[:]
        if i % 3 == 0:
            b[rng.randrange(len(b))] = 0
        elif i % 3 == 1:
            b.pop()
        yield a, b


def malformed():
    eq = eq_request([0, 1], [0, 1])
    rank = rank_request([row()])
    cases = {
        "empty": b"", "nonascii": b"\xff" + eq, "oversize": b"x" * 45_057,
        "second_record": eq + rank, "missing_newline": eq.rstrip(), "crlf": eq.replace(b"\n", b"\r\n"),
        "double_space": eq.replace(b" ", b"  ", 1), "wrong_header": eq.replace(b"V1", b"V2"),
        "unconsumed_token": eq.rstrip() + b" 3\n",
    }
    for source, index, token, name in (
        (eq, 1, b"1025", "oversize_vector"), (eq, 2, b"3", "bad_eq_count"),
        (eq, 3, b"\x00", "embedded_nul"), (eq, 3, b"-0", "negative_zero"),
        (eq, 3, b"+0", "explicit_sign"), (eq, 3, b"00", "leading_zero"),
        (eq, 4, b"9223372036854775808", "signed_overflow"),
        (eq, 4, b"-9223372036854775809", "signed_underflow"),
        (rank, 1, b"33", "too_many_candidates"), (rank, 1, b"2", "bad_rank_count"),
        (rank, 2, b"1000001", "overbound_separation"), (rank, 3, b"2", "bad_availability"),
        (rank, 4, b"-1", "negative_cost"), (rank, 5, b"1000001", "overbound_latency"),
        (rank, 6, b"1000001", "overbound_dependency"), (rank, 7, b"true", "bad_critical"),
    ):
        parts = source.split()
        parts[index] = token
        cases[name] = b" ".join(parts) + b"\n"
    return cases


def assert_call(binary, record, status, result):
    actual = subprocess.run([str(binary)], input=record, capture_output=True, timeout=5)
    assert (actual.returncode, actual.stderr, actual.stdout.splitlines()) == (status, b"", [result]), (
        len(record), record[:100], result, actual,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary", type=Path, required=True)
    binary = p.parse_args().binary.resolve()
    decisions = Counter()
    for rows in rank_vectors():
        result = rank_candidates(rows)
        assert_call(binary, rank_request(rows), 0, rank_response(result))
        decisions[result["status"]] += 1
    for a, b in eq_vectors():
        result = "EQUAL" if equivalent(a, b) else "DIFFERENT"
        assert_call(binary, eq_request(a, b), 0, (result + " 1 0").encode("ascii"))
        decisions[result] += 1
    for raw in malformed().values():
        assert_call(binary, raw, 2, b"REFUSED 1 0 invalid_input -")
    print(json.dumps(dict(schema="orion.discrimination.native-parity.v1", vectors=sum(decisions.values()),
                          decisions=dict(decisions), malformed_refused=sorted(malformed()),
                          execution_authority=False), sort_keys=True))


if __name__ == "__main__":
    main()
