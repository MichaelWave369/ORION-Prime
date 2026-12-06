"""Small deterministic fitted regressors and bounded data-only inference."""
from hashlib import sha256
from math import fsum, isfinite, sqrt
import json

from .data import FEATURES, HORIZONS, SCALES, TARGETS

SCHEMA = "orion.ecologist.weights.v1"
INPUT = "orion.ecologist.observation.v1"
OUTPUT = "orion.ecologist.advisory.v1"
MODELS = ("ridge", "boosted", "ensemble")
WEIGHT_LIMIT = 1_000_000
D, K = len(FEATURES), len(TARGETS)


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def fingerprint(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def decode(raw, limit=WEIGHT_LIMIT):
    if not 0 < len(raw) <= limit:
        raise ValueError("JSON size")
    try:
        return json.loads(raw.decode("ascii"), object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite")))
    except (ValueError, RecursionError) as exc:
        raise ValueError("invalid JSON") from exc


def read(path, limit=WEIGHT_LIMIT):
    with open(path, "rb") as stream:
        raw = stream.read(limit + 1)
    return raw, decode(raw, limit)


def nums(v, size, bound=1e12):
    return type(v) is list and len(v) == size and all(
        type(n) in (int, float) and abs(n) <= bound and isfinite(n) for n in v
    )


def fit_linear(x, y):
    """Normal equations with ridge regularization; multi-output Gaussian elimination."""
    features = list(zip(*x))
    targets = list(zip(*y))
    size = len(features)
    a = [[fsum(p*q for p, q in zip(u, v)) + (2.0 if i == j and i else 0)
          for j, v in enumerate(features)] +
         [fsum(p*q for p, q in zip(u, v)) for v in targets] for i, u in enumerate(features)]
    for i in range(size):
        pivot = max(range(i, size), key=lambda j: abs(a[j][i]))
        a[i], a[pivot] = a[pivot], a[i]
        d = a[i][i]
        if abs(d) < 1e-12:
            raise ArithmeticError("singular ridge fit")
        a[i] = [n/d for n in a[i]]
        for j in range(size):
            if i != j:
                ratio = a[j][i]
                a[j] = [p-ratio*q for p, q in zip(a[j], a[i])]
    return [r[size:] for r in a]


def fit_trees(xs, ys, rounds=36):
    """Squared-error gradient boosting with shared multi-output decision stumps."""
    n = len(xs)
    constant = [fsum(c)/n for c in zip(*ys)]
    residual = [[a-b for a, b in zip(y, constant)] for y in ys]
    # Sorted threshold partitions are fixed for the entire fit.
    splits = []
    for j, col in enumerate(zip(*xs)):
        ranked = sorted(range(n), key=col.__getitem__)
        ends = set()
        for q in (1, 2, 3, 4, 5, 6, 7):
            k = n*q//8
            while 0 < k < n and col[ranked[k-1]] == col[ranked[k]]:
                k += 1
            if 4 <= k <= n-4:
                ends.add(k)
        if ends:
            splits.append((j, ranked, sorted(ends)))
    stumps = []
    for _ in range(rounds):
        total = [fsum(c) for c in zip(*residual)]
        best = None
        for j, order, ends in splits:
            prefix = [0.0]*K
            start = 0
            for k in ends:
                for idx in order[start:k]:
                    for t, val in enumerate(residual[idx]):
                        prefix[t] += val
                start = k
                l = [p/k for p in prefix]
                r = [(a-b)/(n-k) for a, b in zip(total, prefix)]
                gain = fsum(k*p*p+(n-k)*q*q for p, q in zip(l, r))
                if best is None or gain > best[0]+1e-12:
                    best = (gain, j, order, k, l, r)
        if best is None or best[0] < 1e-10:
            break
        _, j, order, k, l, r = best
        l, r = [p*.18 for p in l], [p*.18 for p in r]
        for pos, i in enumerate(order):
            residual[i] = [p-q for p, q in zip(residual[i], l if pos < k else r)]
        stumps.append([j, xs[order[k-1]][j], l, r])
    return constant, stumps


def fit(rows):
    """Fit on a single partition. Validation/evaluation rows are refused."""
    if not rows or any(row["split"] != "train" for row in rows):
        raise ValueError("weights must come only from training rows")
    out = {}
    for h in HORIZONS:
        usable = [r for r in rows if r["horizon"] == h and r["x"] is not None]
        if len(usable) < 16:
            raise ValueError("insufficient training evidence")
        cols = list(zip(*(r["x"] for r in usable)))
        mean = [fsum(c)/len(c) for c in cols]
        std = [max(1e-6, sqrt(fsum((q-m)**2 for q in c)/len(c))) for c,m in zip(cols,mean)]
        x = [[(v-m)/s for v,m,s in zip(r["x"],mean,std)] for r in usable]
        y = [[v/s for v,s in zip(r["y"],SCALES)] for r in usable]
        low, high = [min(c) for c in cols], [max(c) for c in cols]
        constant, trees = fit_trees(x,y)
        out[str(h)] = dict(mean=mean,std=std,low=low,high=high,
                           ridge=fit_linear([[1.0]+k for k in x],y),constant=constant,stumps=trees)
    return dict(schema=SCHEMA, features=list(FEATURES), targets=list(TARGETS), horizons=out)


def validate(w):
    if (type(w) is not dict or set(w) != {"schema","features","targets","horizons"} or
        w["schema"] != SCHEMA or w["features"] != list(FEATURES) or w["targets"] != list(TARGETS) or
        type(w["horizons"]) is not dict or set(w["horizons"]) != {str(h) for h in HORIZONS}):
        raise ValueError("incompatible checkpoint")
    for v in w["horizons"].values():
        if type(v) is not dict or set(v) != {"mean","std","low","high","ridge","constant","stumps"}:
            raise ValueError("checkpoint field set")
        if not all(nums(v[k],D) for k in ("mean","std","low","high")) or not all(
            s >= 1e-6 and lo <= m <= hi for s,lo,m,hi in zip(v["std"],v["low"],v["mean"],v["high"])
        ):
            # fsum/n may differ by <1e-12 on constant inputs.
            if not all(nums(v[k],D) for k in ("mean","std","low","high")) or not all(
                s >= 1e-6 and lo <= hi and lo-1e-9 <= m <= hi+1e-9
                for s,lo,m,hi in zip(v["std"],v["low"],v["mean"],v["high"])
            ):
                raise ValueError("invalid checkpoint feature statistics")
        if (not nums(v["constant"],K) or type(v["ridge"]) is not list or len(v["ridge"]) != D+1 or
            not all(nums(r,K) for r in v["ridge"]) or type(v["stumps"]) is not list or len(v["stumps"]) > 36):
            raise ValueError("invalid checkpoint coefficient shape")
        for r in v["stumps"]:
            if (type(r) is not list or len(r) != 4 or type(r[0]) is not int or not 0 <= r[0] < D or
                not nums([r[1]],1) or not nums(r[2],K) or not nums(r[3],K)):
                raise ValueError("invalid stump")
    return w


def support(v, x):
    return all(lo - .2*(hi-lo) - 1e-6 <= q <= hi + .2*(hi-lo) + 1e-6
               for q,lo,hi in zip(x,v["low"],v["high"]))


def predict(w, model, h, x):
    """Raw research prediction. The public advisory layer applies abstention separately."""
    if model not in MODELS or type(h) is not int or h not in HORIZONS or not nums(x,D):
        raise ValueError("incompatible inference inputs")
    v = w["horizons"][str(h)]
    z = [(a-b)/c for a,b,c in zip(x,v["mean"],v["std"])]
    a = [fsum(p*q for p,q in zip((1.0,*z),col)) for col in zip(*v["ridge"])]
    b = v["constant"][:]
    for j,t,l,r in v["stumps"]:
        b = [p+q for p,q in zip(b,l if z[j] <= t else r)]
    result = a if model == "ridge" else b if model == "boosted" else [(p+q)*.5 for p,q in zip(a,b)]
    return clip(h,[p*s for p,s in zip(result,SCALES)])


def clip(h, p):
    out = [max(0.0,i) for i in p]
    out[0] = min(h+1,max(1.0,out[0]))
    for name in ("atmospheric_imbalance_fraction","ecological_stress_fraction"):
        j = TARGETS.index(name)
        out[j] = min(1.0,out[j])
    return out
