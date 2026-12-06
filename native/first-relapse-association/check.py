"""Compare strict inclusive acquisition/event association in Python and Rust."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from orion.relapse.binding import associate_intervals

HEADER = "ORION_RELAPSE_ASSOCIATION_V1"


def bound(value):
    return "-" if value is None else ":".join(map(str, value))


def request(capture, candidate):
    return f"{HEADER} {bound(capture)} {bound(candidate)}\n".encode()


def vectors():
    periods = (None, (0, 0), (1, 1), (0, 1), (1, 4), (3, 5), (4, 4), (4, 5),
               (5, 7), (0, 1_000_000), (1_000_000, 1_000_000))
    yield from product(periods, repeat=2)
    rng = random.Random(369)
    for _ in range(145):
        capture = sorted((rng.randrange(1_000_001), rng.randrange(1_000_001)))
        candidate = sorted((rng.randrange(1_000_001), rng.randrange(1_000_001)))
        yield capture, candidate


def malformed():
    valid = f"{HEADER} 1:3 2:4\n".encode()
    values = {
        "empty": b"", "oversize": b" " * 97, "wrong_schema": valid.replace(b"V1", b"V2"),
        "nonascii": b"\xff" + valid, "two_records": valid * 2,
        "missing_newline": valid.rstrip(), "crlf": valid.replace(b"\n", b"\r\n"),
        "double_space": valid.replace(b" ", b"  ", 1), "extra_field": valid.rstrip() + b" -\n",
        "truncated": valid.rsplit(b" ", 1)[0] + b"\n",
    }
    for invalid, name in (
        (b"3:1", "inverted_interval"), (b"-1:2", "negative_bound"),
        (b"01:3", "leading_zero"), (b"+1:3", "explicit_sign"),
        (b"1:1000001", "bound_overflow"), (b"1", "missing_endpoint"),
        (b":3", "blank_endpoint"), (b"1:2:3", "extra_endpoint"),
        (b"1.0:3", "fractional_bound"), (b"1:\x00", "nul_bound"),
    ):
        values[name] = HEADER.encode() + b" " + invalid + b" -\n"
    return values


def check(binary, record, expected, code=0):
    actual = subprocess.run([str(binary)], input=record, capture_output=True, timeout=5)
    assert (actual.returncode, actual.stderr, actual.stdout.splitlines()) == (
        code, b"", [expected.encode()],
    ), (record, expected, actual)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    binary = parser.parse_args().binary.resolve()
    totals = Counter()
    for capture, candidate in vectors():
        result = associate_intervals(capture, candidate)
        relation = result["relation"]
        check(binary, request(capture, candidate), f"{relation} 1 0 {bound(result['intersection'])}")
        totals[relation] += 1
    for data in malformed().values():
        check(binary, data, "REFUSED 1 0 -", code=2)
    print(json.dumps(dict(schema="orion.relapse.association-parity.v1", vectors=sum(totals.values()),
                          decisions=dict(totals), malformed_refused=sorted(malformed()),
                          execution_authority=False), sort_keys=True))


if __name__ == "__main__":
    main()
