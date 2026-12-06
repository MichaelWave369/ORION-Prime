"""Partition-bound training, held-out scoring, and replayable evidence."""
from collections import defaultdict
from math import ceil, fsum
from statistics import median
from time import perf_counter_ns

from . import data, model

BASE = ("persistence", "physics")
METHODS = BASE + model.MODELS
REPORT = "orion.first-mind-evaluation.v1"
MANIFEST = "orion.ecologist.model.v1"
BASELINE = "ddf8f4fdc9dc8abcb882e975ce802cabcc4d30eb"
FILES = ("dataset-manifest.json", "weights.json", "evaluation.json", "example-observation.json")
NORM = data.SCALES


def mean(xs):
    return fsum(xs)/len(xs) if xs else None


def rounded(x):
    return None if x is None else round(x, 9)


def norm(err):
    return fsum(e/s for e,s in zip(err,NORM))/len(NORM)


def quantile(x, q):
    return sorted(x)[ceil(len(x)*q)-1]


def partition(rows):
    families, missions = defaultdict(set), defaultdict(set)
    parts = {key:[] for key in ("train","validation","test")}
    keys = set()
    for r in rows:
        key = (r["mission"],r["tick"],r["horizon"])
        if key in keys or r["horizon"] not in data.HORIZONS:
            raise ValueError("duplicate or invalid observation")
        keys.add(key)
        s = r["split"]
        families[r["family"]].add(s)
        missions[r["mission"]].add((s,r["family"]))
        parts[s].append(r)
        if not model.nums(r["y"],len(data.TARGETS)) or (
            r["x"] is not None and not model.nums(r["x"],len(data.FEATURES))
        ):
            raise ValueError("unusable dataset record")
        for b in BASE:
            if (r["x"] is None) != (r[b] is None) or (r[b] is not None and
                    not model.nums(r[b],len(data.TARGETS))):
                raise ValueError("comparison telemetry mismatch")
    if not all(parts.values()) or any(len(x)!=1 for x in (*families.values(), *missions.values())):
        raise ValueError("mission or fault family crosses split")
    # Split validation by whole mission, stratified by family; test never participates.
    val_missions = defaultdict(set)
    for r in parts["validation"]:
        val_missions[r["family"]].add(r["mission"])
    if any(len(m) < 2 for m in val_missions.values()):
        raise ValueError("validation family needs at least two missions")
    calibration = {m for ids in val_missions.values() for m in sorted(ids)[1::2]}
    return parts, calibration


def forecasts(w, method, rows):
    for r in rows:
        if r["x"] is None:
            yield r, None
        else:
            p = r[method] if method in BASE else model.predict(w,method,r["horizon"],r["x"])
            yield r, p


def errors(r,p):
    return [abs(a-b) for a,b in zip(r["y"],p)]


def calibrate(w, rows):
    """Empirical 90th percentile of per-mission worst absolute error, not a formal guarantee."""
    radii = {}
    for method in model.MODELS:
        m = defaultdict(dict)
        for r,p in forecasts(w,method,rows):
            if p is not None:
                group = m[r["horizon"]]
                prior = group.get(r["mission"],[0.0]*len(data.TARGETS))
                group[r["mission"]] = [max(a,b) for a,b in zip(prior,errors(r,p))]
        if set(m) != set(data.HORIZONS):
            raise ValueError("insufficient calibration")
        radii[method] = {str(h):[quantile(c,.9) for c in zip(*mission_errors.values())]
                         for h,mission_errors in m.items()}
    return radii


def abstention(w,radii,method,h,x):
    if x is None:
        return "missing_telemetry"
    if not model.support(w["horizons"][str(h)],x):
        return "outside_training_support"
    radii = radii[method][str(h)]
    # ETA uncertainty is compared with this forecast's window, not the global loss scale.
    if radii[0] > .75*h or norm(radii) > .75:
        return "validation_error_too_wide"
    return None


def score(w, rows, method, radii=None):
    groups = {h:[] for h in data.HORIZONS}
    by_mission = defaultdict(list)
    worst = []
    overall, allowed = [], []
    for r,p in forecasts(w,method,rows):
        groups[r["horizon"]].append((r,p))
        if p is None:
            continue
        e = norm(errors(r,p))
        overall.append(e)
        by_mission[(r["mission"],r["family"])].append(e)
        worst.append((e,r,p))
        if not radii or not abstention(w,radii,method,r["horizon"],r["x"]):
            allowed.append(e)
    hs = {}
    for h,all_rows in groups.items():
        usable = [(r,p) for r,p in all_rows if p is not None]
        errs, cover, lead, onset_lead = [], [], [], {}
        counts = dict(tp=0,fp=0,tn=0,fn=0)
        unique_misses = set()
        reasons = defaultdict(int)
        selective = []
        for r,p in all_rows:
            if p is None:
                reasons["missing_telemetry"] += 1
                continue
            err = errors(r,p)
            errs.append(err)
            flag = p[0] < h + .5
            truth = r["y"][0] <= h
            counts[("tp" if truth else "fp") if flag else ("fn" if truth else "tn")] += 1
            if flag and truth:
                lead.append(r["y"][0])
                if r["y"][0] > 1:
                    evt = (r["mission"],r["tick"]+r["y"][0])
                    onset_lead[evt] = max(onset_lead.get(evt,0),r["y"][0])
            elif truth and r["y"][0] > 1:
                unique_misses.add((r["mission"],r["tick"]+r["y"][0]))
            if radii:
                radius = radii[method][str(h)]
                cover.extend(e <= c+1e-9 for e,c in zip(err,radius))
                reason = abstention(w,radii,method,h,r["x"])
                if reason:
                    reasons[reason] += 1
                else:
                    selective.append(norm(err))
        hs[str(h)] = dict(total=len(all_rows),scored=len(usable),
            mae={t:rounded(mean(list(e))) for t,e in zip(data.TARGETS,zip(*errs))},
            events=dict(counts,mean_lead_h=rounded(mean(lead)),
                        warned_event_ticks_before_next_hour=len(onset_lead),
                        missed_event_ticks_before_next_hour=len(unique_misses-onset_lead.keys()),
                        mean_best_warning_lead_h=rounded(mean(list(onset_lead.values())))),
            interval_coverage=rounded(mean(cover)), abstentions=dict(sorted(reasons.items())),
            advisory_support_rows=len(selective) if radii else None,
            selective_normalized_mae=rounded(mean(selective)))
    ranked = sorted(((mean(e),m,f) for (m,f),e in by_mission.items()), reverse=True)
    worst.sort(key=lambda x:(-x[0],x[1]["mission"],x[1]["tick"],x[1]["horizon"]))
    return dict(normalized_mae=rounded(mean(overall)),rows=len(rows),scored=len(overall),
        supported_rows=len(allowed) if radii else None,horizons=hs,
        worst_missions=[dict(mission=m,family=f,normalized_mae=rounded(e)) for e,m,f in ranked[:8]],
        worst_predictions=[dict(mission=r["mission"],family=r["family"],tick=r["tick"],
                                horizon=r["horizon"],normalized_error=rounded(e),
                                truth=r["y"],prediction=[round(i,8) for i in p]) for e,r,p in worst[:8]])


def observation(x,h):
    return dict(schema=model.INPUT, domain="synthetic_first_garden", horizon_h=h, features=x)


def build():
    meta,rows = data.generate()
    parts,cal_ids = partition(rows)
    v_fit = [r for r in parts["validation"] if r["mission"] not in cal_ids]
    v_cal = [r for r in parts["validation"] if r["mission"] in cal_ids]
    w = model.validate(model.fit(parts["train"]))
    radii = calibrate(w,v_cal)
    validation = {m:score(w,v_fit,m) for m in METHODS}
    selected = min(model.MODELS,key=lambda m:(validation[m]["normalized_mae"],m))
    test = {m:score(w,parts["test"],m,radii if m not in BASE else None) for m in METHODS}
    t = test[selected]
    def beats(scores):
        return all(scores[selected]["normalized_mae"] <= .99*scores[b]["normalized_mae"] for b in BASE)
    checks = {
        "validation_beats_both_by_one_percent":beats(validation),
        "test_beats_both_by_one_percent":beats(test),
        "no_more_test_missed_windows_than_best_baseline":sum(v["events"]["fn"] for v in t["horizons"].values()) <=
            min(sum(v["events"]["fn"] for v in test[b]["horizons"].values()) for b in BASE),
        "test_interval_coverage_each_horizon_at_least_80_percent":all(
            v["interval_coverage"] >= .8 for v in t["horizons"].values()),
        "test_support_at_least_75_percent_of_all_windows":t["supported_rows"] >= .75*t["rows"],
    }
    admitted = all(checks.values())
    verdict = dict(candidate=selected,disposition="RESEARCH_ADVISORY" if admitted else "NOT_PROMOTED",
                   reason="All predeclared research gates passed." if admitted else
                   "Predeclared research gates failed: "+", ".join(k for k,v in checks.items() if not v),
                   gates=checks)
    rows_sha = model.fingerprint(model.encode(rows))
    examples = [r for r in v_fit if r["x"] is not None]
    examples.sort(key=lambda r:(r["horizon"] != 24,r["mission"],r["tick"],r["horizon"]))
    example = next((r for r in examples if not abstention(w,radii,selected,r["horizon"],r["x"])),
                   examples[0])
    ds = dict(meta,reference_revision=BASELINE,rows_sha256=rows_sha,
              split_counts={k:dict(rows=len(p),missions=len({r["mission"] for r in p}),
                                  families=sorted({r["family"] for r in p})) for k,p in parts.items()},
              selection_missions=sorted({r["mission"] for r in v_fit}),calibration_missions=sorted(cal_ids))
    report = dict(schema=REPORT, authority="none", dataset=dict(sha256=rows_sha,split_counts=ds["split_counts"]),
                  validation_selection=validation,test=test, selection=verdict,
                  targets=list(data.TARGETS),horizons=list(data.HORIZONS),loss_scales=list(NORM),
                  calibration=dict(method="empirical 90th percentile of mission max absolute residuals",
                                   guaranteed=False,missions=len(cal_ids),radii=radii),
                  mean_lead_definition="Window truth hours, conditional on a true warning; see unique event tick metric.",
                  runtime_measurement="Run benchmark-latency; wall clock is intentionally excluded from replay.")
    if hasattr(data,"counterfactual"):
        report["deterministic_counterfactual"] = data.counterfactual("train-36900",120,24)
    objects = dict(zip(FILES,(ds,w,report,observation(example["x"],example["horizon"]))))
    files = {k:model.encode(v) for k,v in objects.items()}
    manifest = dict(schema=MANIFEST,model_id="orion.ecologist",version="0.1.0",state="research",
                    authority="none",domain="synthetic_first_garden",reference_revision=BASELINE,
                    input_schema=model.INPUT,output_schema=model.OUTPUT,weights_schema=model.SCHEMA,
                    runtime="Python 3.12+ standard library; CPU; no network or tools",
                    files={k:model.fingerprint(v) for k,v in files.items()},dataset_rows_sha256=rows_sha,
                    selection=verdict)
    files["model-manifest.json"] = model.encode(manifest)
    return files, rows


def timing(w, method, x, h, repeats=1000):
    if not (type(repeats) is int and 1 <= repeats <= 10000):
        raise ValueError("repeats outside bounds")
    for _ in range(20):
        model.predict(w,method,h,x)
    elapsed = []
    for _ in range(repeats):
        start = perf_counter_ns()
        model.predict(w,method,h,x)
        elapsed.append(perf_counter_ns()-start)
    return dict(candidate=method,repeats=repeats,median_us=median(elapsed)/1000,
                p95_us=quantile(elapsed,.95)/1000,scope="CPU raw scoring only")
