"""Build independent parity vectors and compare raw Rust vs Python model scores."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from orion.mind import model


def request(w, candidate, horizon, obs):
    """Pack untrusted numeric inputs, never commands or executable checkpoint code."""
    v = w["horizons"][str(horizon)]
    row = ["ORION_MIND_SCORE_V1", candidate, horizon, len(obs), model.K, len(v["stumps"])]
    row.extend(model.SCALES)
    row.extend(n for features in zip(obs, v["mean"], v["std"]) for n in features)
    row.extend(n for coefs in v["ridge"] for n in coefs)
    row.extend(v["constant"])
    for feature, threshold, left, right in v["stumps"]:
        row.extend((feature, threshold, *left, *right))
    return (" ".join(map(str, row)) + "\n").encode("ascii")


def vectors(v):
    for key in ("mean", "low", "high"):
        yield key, v[key][:]
    for i in range(1, 6):
        # Recombine measured training bounds, independently of the native scorer.
        yield f"mixed_{i}", [a+(b-a)*((i+3*j) % 7)/6 for j, (a, b) in enumerate(zip(v["low"], v["high"]))]
    for i, (j, threshold, _, _) in enumerate(v["stumps"][:4]):
        base = v["mean"][:]
        center = v["mean"][j] + threshold*v["std"][j]
        delta = max(8*math.ulp(center), 1e-5*v["std"][j])
        for desc, q in (("below", center-delta), ("center", center), ("above", center+delta)):
            base[j] = q
            z = (q-v["mean"][j])/v["std"][j]
            if (desc == "below" and z >= threshold) or (desc == "above" and z <= threshold):
                raise AssertionError("failed to exercise both sides of an actual trained threshold")
            yield f"stump_{i}_{desc}", base[:]


def invoke(binary, data):
    return subprocess.run([binary], input=data, capture_output=True, timeout=10, check=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary", required=True, type=Path)
    p.add_argument("--weights", required=True, type=Path)
    p.add_argument("--observation", type=Path, help="optional retained observation example")
    p.add_argument("--sha256", help="optional independently supplied expected checkpoint digest")
    args = p.parse_args()
    raw, obj = model.read(args.weights)
    digest = hashlib.sha256(raw).hexdigest()
    if args.sha256 is not None and args.sha256 != digest:
        p.error("unexpected checkpoint SHA-256")
    w = model.validate(obj)
    if (len(model.TARGETS) != 11 or model.TARGETS[2] != "atmospheric_imbalance_fraction" or
        model.TARGETS[10] != "ecological_stress_fraction"):
        p.error("unexpected scorer target layout")
    example = None
    if args.observation is not None:
        _, example = model.read(args.observation, 32768)
        if (type(example) is not dict or
            set(example) != {"schema", "domain", "horizon_h", "features"} or
            example["schema"] != model.INPUT or example["domain"] != "synthetic_first_garden" or
            type(example["horizon_h"]) is not int or example["horizon_h"] not in model.HORIZONS or
            not model.nums(example["features"], model.D)):
            p.error("invalid retained observation")
    binary = str(args.binary.resolve())
    total = 0
    max_abs = 0.0
    max_normalized = 0.0
    for horizon in model.HORIZONS:
        inputs = list(vectors(w["horizons"][str(horizon)]))
        if example is not None and horizon == example["horizon_h"]:
            inputs.append(("retained_observation", example["features"]))
        for label, obs in inputs:
            for candidate in model.MODELS:
                sample = request(w, candidate, horizon, obs)
                proc = invoke(binary, sample)
                if proc.returncode:
                    raise AssertionError(proc.stderr.decode("ascii", errors="replace"))
                actual = [float(s) for s in proc.stdout.split()]
                expected = model.predict(w, candidate, horizon, obs)
                if len(actual) != model.K:
                    raise AssertionError("native target count")
                for name, x, y, scale in zip(model.TARGETS, expected, actual, model.SCALES):
                    abs_error = abs(x-y)
                    normalized = abs_error / max(scale, abs(x))
                    if not math.isfinite(y) or normalized > 1e-10:
                        raise AssertionError(f"{candidate}/{horizon}/{label}/{name}: Python={x} Rust={y}")
                    max_abs = max(max_abs, abs_error)
                    max_normalized = max(max_normalized, normalized)
                total += 1
    parts = sample.split()
    invalid = {
        "empty": b"",
        "wrong_protocol": b" ".join([b"INVALID", *parts[1:]]),
        "wrong_head": b" ".join([parts[0], b"action", *parts[2:]]),
        "wrong_horizon": b" ".join([*parts[:2], b"25", *parts[3:]]),
        "too_many_features": b" ".join([*parts[:3], b"129", *parts[4:]]),
        "wrong_target_count": b" ".join([*parts[:4], b"10", *parts[5:]]),
        "too_many_stumps": b" ".join([*parts[:5], b"37", *parts[6:]]),
        "nonfinite": b" ".join([*parts[:6], b"NaN", *parts[7:]]),
        "nonpositive_scale": b" ".join([*parts[:6], b"0", *parts[7:]]),
        "zero_std": b" ".join([*parts[:19], b"0", *parts[20:]]),
        "truncated": b" ".join(parts[:-1]),
        "trailing": sample + b" trailing",
        "non_ascii": sample + b"\xc3\xa9",
        "oversized": b" " * 1_000_001,
    }
    if int(parts[5]) > 0:
        last_index = len(parts) - (2+2*model.K)
        invalid["stump_feature_out_of_range"] = b" ".join([*parts[:last_index], parts[3], *parts[last_index+1:]])
    for label, data in invalid.items():
        proc = invoke(binary, data)
        if proc.returncode != 2 or proc.stdout or not proc.stderr.startswith(b"First Mind score refused:"):
            raise AssertionError(f"{label}: native scorer did not cleanly refuse")
    print(json.dumps(dict(schema="orion.ecologist.native-parity.v1", weights_sha256=digest,
                          included_retained_observation=example is not None,
                          vectors=total, max_abs_error=max_abs, max_normalized_error=max_normalized,
                          norm_tolerance=1e-10, rejected=sorted(invalid)), sort_keys=True))


if __name__ == "__main__":
    main()
