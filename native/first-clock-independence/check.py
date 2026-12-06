"""Check independent integer clock model/interval and pair parity."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from orion.independence.clocks import clock_interval, pair_intervals

KEYS = ("offset_min", "offset_max", "drift_min", "drift_max", "drift_denominator", "uncertainty")


def _bound(value):
    return "-" if value is None else ":".join(map(str, value))


def interval_request(stamp, row):
    fields = (stamp, *(row[key] for key in KEYS))
    return ("ORION_CLOCK_INTERVAL_V1 " + " ".join(map(str, fields)) + "\n").encode()


def pair_request(left, right):
    return f"ORION_CLOCK_PAIR_V1 {_bound(left)} {_bound(right)}\n".encode()


def interval_vectors():
    for stamp, offset, drift, u in product(
        (0, 1, 2, 3, 47, 1_000_000, 3_000_000),
        ((-3, -1), (0, 0), (-1, 2), (3, 6)),
        ((-9, -9), (-1, 1), (0, 0), (1, 3), (10, 10)),
        (0, 1, 4),
    ):
        yield stamp, dict(zip(KEYS, (*offset, *drift, 10, u), strict=True))
    yield 0, dict(zip(KEYS, (1_000_000, 1_000_000, -999_999, -999_999, 1_000_000, 1_000_000), strict=True))
    yield 3_000_000, dict(zip(KEYS, (-1_000_000, 1_000_000, -999_999, 1_000_000, 1_000_000, 1_000_000), strict=True))
    rng = random.Random(369)
    for _ in range(65):
        d = rng.randint(1, 1_000_000)
        lo = rng.randint(-d+1, d)
        hi = rng.randint(lo, d)
        a = rng.randint(-1_000_000, 1_000_000)
        b = rng.randint(a, 1_000_000)
        yield rng.randrange(3_000_001), dict(zip(KEYS, (a, b, lo, hi, d, rng.randrange(1_000_001)), strict=True))


def pair_vectors():
    periods = (None, (0, 0), (2, 2), (0, 2), (1, 4), (2, 3), (3, 5), (1_000_000, 1_000_000))
    yield from product(periods, repeat=2)


def malformed():
    raw = b"ORION_CLOCK_INTERVAL_V1 15 0 0 -1 1 10 0\n"
    cases = {
        "empty": b"", "oversize": b" " * 161, "unknown_schema": raw.replace(b"V1", b"V2"),
        "non_ascii": b"\xff" + raw, "trailing_record": raw * 2, "missing_newline": raw.rstrip(),
        "extra_space": raw.replace(b" ", b"  ", 1), "truncated": raw.rsplit(b" ", 1)[0] + b"\n",
        "crlf": raw.replace(b"\n", b"\r\n"), "negative_pair": b"ORION_CLOCK_PAIR_V1 -1:0 -\n",
        "inverted_pair": b"ORION_CLOCK_PAIR_V1 - 2:1\n",
        "out_of_range_pair": b"ORION_CLOCK_PAIR_V1 0:1000001 -\n",
        "pair_bad_syntax": b"ORION_CLOCK_PAIR_V1 0:1:2 -\n",
        "pair_extra_field": b"ORION_CLOCK_PAIR_V1 - - -\n",
    }
    for pos, value, name in (
        (1, b"3000001", "stamp_overflow"), (1, b"+15", "explicit_sign"),
        (1, b"015", "leading_zero"), (1, b"-1", "negative_stamp"),
        (2, b"1", "inverted_offset"), (2, b"-1000001", "offset_underflow"),
        (3, b"1000001", "offset_overflow"), (4, b"-10", "oscillator_stops"),
        (4, b"2", "inverted_drift"), (5, b"11", "drift_overflow"),
        (6, b"0", "zero_denominator"), (6, b"1000001", "denominator_overflow"),
        (7, b"1000001", "uncertainty_overflow"), (7, b"-0", "negative_zero"),
    ):
        fields = raw.split()
        fields[pos] = value
        cases[name] = b" ".join(fields) + b"\n"
    return cases


def call(binary, raw, expected, code=0):
    response = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=5)
    assert (response.returncode, response.stderr, response.stdout.splitlines()) == (
        code, b"", [expected.encode()],
    ), (raw, response, expected)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary", type=Path, required=True)
    binary = p.parse_args().binary.resolve()
    totals = Counter()
    for stamp, row in interval_vectors():
        result = clock_interval(stamp, **row)
        call(binary, interval_request(stamp, row),
             f"{result['status']} 1 0 {result['reason']} {_bound(result['interval'])}")
        totals[result["status"]] += 1
    for left, right in pair_vectors():
        result = pair_intervals(left, right)
        call(binary, pair_request(left, right), f"{result['relation']} 1 0 {_bound(result['intersection'])}")
        totals[result["relation"]] += 1
    for record in malformed().values():
        call(binary, record, "REFUSED 1 0 invalid_input -", code=2)
    print(json.dumps(dict(schema="orion.independence.clock-parity.v1", vectors=sum(totals.values()),
                          decisions=dict(totals), malformed_refused=sorted(malformed()),
                          execution_authority=False), sort_keys=True))


if __name__ == "__main__":
    main()
