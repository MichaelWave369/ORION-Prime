"""Check Python/Rust witness gate parity without external dependencies."""
import argparse
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from orion.recovery.native_contract import MAX_MASK, gate


def request(vector):
    fields = (vector["streak"], vector["required_streak"], int(vector["qualified"]),
              vector["min_independent"], len(vector["witness_masks"]), *vector["witness_masks"])
    return ("ORION_RECOVERY_GATE_V1 " + " ".join(map(str, fields)) + "\n").encode("ascii")


def response(result):
    return "{} {} {} {} {}".format(
        result["state"], result["independent_count"], int(result["simulation_only"]),
        int(result["execution_authority"]), result["reason"],
    ).encode("ascii")


def vectors():
    masks = ((), (1,), (1, 1), (1, 2), (3, 1, 2), (3, 6, 12),
             (1 << 63, 1), (MAX_MASK,) * 12,
             tuple(1 << i for i in range(12)), (7, 3, 5, 6, 8, 16))
    for streak, required, qualified, minimum, witness_masks in product(
        (0, 1, 3, 1_000_000), (1, 3, 1_000_000), (False, True), (1, 2, 12), masks,
    ):
        yield dict(streak=streak, required_streak=required, qualified=qualified,
                   min_independent=minimum, witness_masks=witness_masks)


def malformed():
    raw = b"ORION_RECOVERY_GATE_V1 3 3 1 2 2 1 2\n"
    fields = raw.split()
    cases = {
        "empty": b"", "nonascii": b"\xff" + raw, "extra": raw.rstrip() + b" 4\n",
        "truncated": b" ".join(fields[:-1]) + b"\n", "oversize": raw + b" " * 320,
        "wrong_header": raw.replace(b"V1", b"V2"), "no_terminator": raw.rstrip(),
        "two_records": raw * 2, "extra_delimiter": raw.replace(b" ", b"  ", 1),
        "noncanonical_terminator": raw.replace(b"\n", b"\r\n"),
    }
    for index, token, name in (
        (1, b"-1", "negative_streak"), (1, b"+3", "explicit_sign"),
        (1, b"03", "leading_zero"), (1, b"1000001", "overbound_streak"),
        (2, b"0", "zero_required_streak"), (2, b"1000001", "overbound_required_streak"),
        (3, b"2", "invalid_boolean"), (3, b"true", "word_boolean"),
        (4, b"0", "zero_minimum"), (4, b"13", "overbound_minimum"),
        (5, b"0", "mask_count_mismatch"), (5, b"13", "overbound_witness_count"),
        (6, b"0", "zero_mask"), (6, b"18446744073709551616", "mask_overflow"),
    ):
        altered = fields[:]
        altered[index] = token
        cases[name] = b" ".join(altered) + b"\n"
    return cases


def call(binary, raw):
    return subprocess.run([str(binary)], input=raw, capture_output=True, timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    binary = parser.parse_args().binary.resolve()
    total = 0
    for vector in vectors():
        result = call(binary, request(vector))
        expected = response(gate(**vector))
        assert (result.returncode, result.stderr, result.stdout.splitlines()) == (0, b"", [expected]), (
            vector, expected, result,
        )
        total += 1
    invalid = malformed()
    for name, raw in invalid.items():
        result = call(binary, raw)
        assert (result.returncode, result.stderr, result.stdout.splitlines()) == (
            2, b"", [b"REFUSED 0 1 0 invalid_input"],
        ), (name, result)
    print(json.dumps(dict(schema="orion.recovery.witness-gate-parity.v1", vectors=total,
                          malformed_refused=sorted(invalid), execution_authority=False),
                     sort_keys=True))


if __name__ == "__main__":
    main()
