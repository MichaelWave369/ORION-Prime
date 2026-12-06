"""First Council's isolated, telemetry-matched forecasting research.

No model or output in this module is an intent, a grant or a plant controller.
"""
from dataclasses import asdict, replace
from math import atan2, ceil, fsum, pi, sqrt
from pathlib import Path
from random import Random

from orion.breath import model as breath
from orion.garden import model as garden
from orion.mind import data, model

SCHEMA = "orion.first-council-forecast.v1"
BASE = "983d799b1b197550b6837ead777ceaefd975537b"
PRIOR_WEIGHTS = "c95f848df911a917f1443d1c7e6c65d511af80c008a8696656191b1f7bfb8ee7"
ANCHORS = (41, 93, 142, 201, 295)
METHODS = ("persistence", "equal_telemetry_physics", "locked_ridge", "physics_residual", "uncertain_hybrid")
FAMILIES = (
    ("train", "warm_nutrient_lag", garden.Fault(cooling=.61, nutrient_lock=.47)),
    ("train", "weak_pump_dim", garden.Fault(circulation=.58, light=.73)),
    ("train", "respiration_solar_sag", garden.Fault(respiration=1.5, solar=.7)),
    ("calibration", "warm_photo_loss", garden.Fault(cooling=.42, photo=.52)),
    ("calibration", "sun_pump_loss", garden.Fault(solar=.55, circulation=.42)),
    ("test", "depleted_buffers_reseed", garden.Fault(crop=.19, respiration=2.2)),
    ("test", "dark_thermal_coupling", garden.Fault(light=.02, cooling=.18)),
    ("test", "pump_power_drift", garden.Fault(circulation=.19, solar=.3)),
    ("test", "nutrient_cooling_dropouts", garden.Fault(nutrient_lock=.88, cooling=.27)),
)


def missions():
    for group, (split, family, fault) in enumerate(FAMILIES):
        for i, mode in enumerate(garden.MODES):
            seed = 205000 + group*701 + i*83
            rng = Random(seed)
            inputs = {k: round(rng.uniform(.76,1.24),7) for k in
                      ("food","water","nutrients","biomass","atmosphere")}
            if family == "depleted_buffers_reseed":
                inputs.update(food=.29+.12*i, nutrients=.023+.01*i, biomass=.38+.2*i)
            start = rng.randrange(58,82)
            duration = rng.randrange(119,147) if split == "test" else rng.randrange(51,104)
            yield data.Mission(f"council-{seed}",split,family,seed,mode,
                               inputs,463,start,start+duration,fault)


def spectrum(v):
    return dict(zip(data.FEATURES,v,strict=True))


def nominal_state(x):
    """Reconstruct a partial twin using only the exact common rounded feature vector."""
    s = spectrum(x)
    w = garden.initial()
    mode = next(k for k in garden.MODES if s["mode_"+k] == 1)
    phase = round(24*atan2(s["hour_sin"],s["hour_cos"])/(2*pi)) % 24
    zones = []
    for prior in w.breath.zones:
        t = s[f"{prior.name}_temperature_k"]
        q = s[f"{prior.name}_pressure_kpa"]
        o = s[f"{prior.name}_o2_kpa"]
        c = s[f"{prior.name}_co2_kpa"]
        if t <= 0 or q + 1e-7 < o + c:
            raise ValueError("inconsistent simulated zone")
        k = 1000*prior.volume_m3/(breath.R*t)
        # Unmeasured gas is treated as inert nitrogen. No humidity history, H2 or CH4
        # is reconstructed from true hidden state; their initialized ancillary pools remain nominal.
        gas = breath.mix(O2=o*k,CO2=c*k,N2=max(0,q-o-c)*k)
        zones.append(replace(prior,gas=gas,heat_kj=t*prior.heat_capacity_kj_k))
    f = s["food_reserve_mol"]
    a = s["nutrient_buffer_growth_mol"]
    observed = replace(w.breath,tick=phase,zones=tuple(zones),food=breath.mix(C6H12O6=.8*f),
                       potable=breath.mix(H2O=s["potable_water_mol"]), battery_kwh=min(s["battery_kwh"],120))
    g = replace(w.garden,edible=0.0,emergency=.2*f, standing=s["standing_biomass_mol"],
                mineral_n=a*garden.N_RATE,mineral_p=a*garden.P_RATE)
    observed.validate()
    return garden.World(observed,g),mode


def physics(x):
    w,mode = nominal_state(x)
    projected = data._rollout(w,mode,max(data.HORIZONS))
    return {h:data._target(projected[:h],mode) for h in data.HORIZONS}


def persistence(x,h):
    d = spectrum(x)
    w,mode = nominal_state(x)
    return data._persistence(w,x[:len(data.SIGNALS)],mode,h,d["harvest_rate_6h_mol_h"])


def sample(spec):
    trace = data._trace(spec)
    lo,hi = spec.start,spec.stop
    readings = [data._signals(w,flow) for w,flow in trace]
    # Drift is deliberately observation-only in this benchmark; the unchanged
    # twin generates one truth trajectory for both clean and stressed views.
    drift = [data._signals(data._measure(w, min(95., (i-lo)*2.6)) if lo < i < hi else w,flow)
             for i,(w,flow) in enumerate(trace)] if spec.family=="pump_power_drift" else None

    def vector(ref,t):
        rate = fsum(ref[i][-2] for i in range(t-5,t+1))/6
        return data._encode(ref[t],ref,t,spec.mode,rate)

    for t in ANCHORS:
        kind = "clean"
        x = vector(readings,t)
        if spec.family=="nutrient_cooling_dropouts" and lo <= t < hi+24:
            x,kind = None,"missing"
        if drift is not None and lo <= t < hi+24:
            x,kind = vector(drift,t),"drift"
        pred = physics(x) if x is not None else None
        clean = vector(readings,t) if kind=="drift" else None
        matched = physics(clean) if clean is not None else None
        for h in data.HORIZONS:
            y = data._target(trace[t+1:t+1+h],spec.mode)
            yield dict(mission=spec.id,split=spec.split,family=spec.family,tick=t,horizon=h,
                       quality=kind,x=x,y=y,physics=pred[h] if pred else None,
                       clean=clean,clean_physics=matched[h] if matched else None)


def normalized(e):
    return fsum(abs(v)/s for v,s in zip(e,data.SCALES,strict=True))/len(e)


def diff(a,b):
    return [p-q for p,q in zip(a,b,strict=True)]


def fit(rows):
    if not rows or any(r["split"]!="train" for r in rows):
        raise ValueError("only training rows may fit the residual")
    result = {}
    for h in data.HORIZONS:
        group = [r for r in rows if r["horizon"]==h]
        x = [r["x"] for r in group]
        cols = list(zip(*x))
        means = [fsum(c)/len(c) for c in cols]
        sd = [max(1e-6,sqrt(fsum((v-a)**2 for v in c)/len(c))) for a,c in zip(means,cols)]
        bounds = [[min(c),max(c)] for c in cols]
        y = [[v/s for v,s in zip(diff(r["y"],r["physics"]),data.SCALES)] for r in group]
        matrix = [[1.]+[(v-a)/b for v,a,b in zip(u,means,sd)] for u in x]
        result[str(h)] = dict(mean=means,std=sd,bounds=bounds,coef=model.fit_linear(matrix,y))
    return result


def forecasts(w,params,x,base,h):
    r = params[str(h)]
    a = [1.]+[(v-m)/s for v,m,s in zip(x,r["mean"],r["std"])]
    delta = [fsum(i*j for i,j in zip(a,c))*s for c,s in zip(zip(*r["coef"]),data.SCALES)]
    residual = model.clip(h,[x+y for x,y in zip(base,delta)])
    support = all(lo-.2*(hi-lo)-1e-6<=v<=hi+.2*(hi-lo)+1e-6 for v,(lo,hi) in zip(x,r["bounds"]))
    disagreement = normalized(diff(residual,base))
    # Predeclared conservative OOD/disagreement fallback. No forecast is
    # fabricated from absent measurements; intervals remain descriptive.
    alpha = .5 if support and disagreement<=.2 else 0
    hybrid = model.clip(h,[p+alpha*(q-p) for p,q in zip(base,residual)])
    return dict(zip(METHODS,(persistence(x,h),base,model.predict(w,"ridge",h,x),residual,hybrid))),alpha


def intervals(rows,w,params):
    result={}
    for h in data.HORIZONS:
        by_mission={}
        for r in rows:
            if r["horizon"] != h:
                continue
            p,_ = forecasts(w,params,r["x"],r["physics"],h)
            e = [abs(v) for v in diff(r["y"],p["uncertain_hybrid"])]
            by_mission[r["mission"]] = [max(a,b) for a,b in zip(e,by_mission.get(r["mission"],[0]*len(e)))]
        result[str(h)] = [sorted(c)[ceil(.9*len(c))-1] for c in zip(*by_mission.values())]
    return result


def evaluate(test,w,params,radii):
    sums = {k:{m:[] for m in METHODS} for k in ("all","clean","drift","drift_matched_control","missing")}
    misses = {m:0 for m in METHODS}
    false_alarms = dict(misses)
    fallback, cover, observed = 0,0,0
    by_h = {str(h):{m:[] for m in METHODS} for h in data.HORIZONS}
    for r in test:
        h = r["horizon"]
        if r["x"] is None:
            continue
        out,a = forecasts(w,params,r["x"],r["physics"],h)
        fallback += a==0
        e = diff(r["y"],out["uncertain_hybrid"])
        cover += sum(abs(x)<=v+1e-9 for x,v in zip(e,radii[str(h)]))
        observed += len(e)
        for k,p in out.items():
            raw = normalized(diff(p,r["y"]))
            sums["all"][k].append(raw)
            sums[r["quality"]][k].append(raw)
            by_h[str(h)][k].append(raw)
            misses[k] += p[0]>=h+.5 and r["y"][0]<=h
            false_alarms[k] += p[0]<h+.5 and r["y"][0]>h
        if r["clean"] is not None:
            p,_=forecasts(w,params,r["clean"],r["clean_physics"],h)
            for k,v in p.items():
                sums["drift_matched_control"][k].append(normalized(diff(v,r["y"])))

    def stats(d, total=None):
        return {k:dict(scored=len(v),total=len(v) if total is None else total,
                       normalized_mae=round(fsum(v)/len(v),9) if v else None)
                for k,v in d.items()}

    return dict(by_quality={k:stats(v, sum(r["quality"]==k for r in test) if k!="all"
                 and k!="drift_matched_control" else len(test) if k=="all" else None)
                 for k,v in sums.items()},by_horizon={h:stats(v,sum(r["horizon"]==int(h) for r in test))
                 for h,v in by_h.items()},missed_event_windows=misses,false_alarm_windows=false_alarms,
                hybrid_physics_fallbacks=fallback,hybrid_interval_coverage=round(cover/observed,9))


def build():
    path = Path(__file__).resolve().parents[2]/"docs/evidence/first-mind/weights.json"
    raw,w = model.read(path)
    if model.fingerprint(raw)!=PRIOR_WEIGHTS:
        raise ValueError("unexpected inherited checkpoint")
    w = model.validate(w)
    groups = {x:[] for x in ("train","calibration","test")}
    manifests = []
    previous_ids = {s.id for s in data.missions()}
    previous_families = {s.family for s in data.missions()}
    previous_seeds = {s.seed for s in data.missions()}
    for spec in missions():
        if spec.id in previous_ids or spec.family in previous_families or spec.seed in previous_seeds:
            raise ValueError("reused prior mission, seed or family")
        rows = list(sample(spec))
        groups[spec.split].extend(rows)
        manifests.append(dict(asdict(spec),row_count=len(rows),rows_sha256=sha(rows)))
    sets = [{r["family"] for r in rows} for rows in groups.values()]
    if sum(map(len,sets))!=len(set.union(*sets)) or len({m["id"] for m in manifests})!=len(manifests):
        raise ValueError("partition leakage")
    params = fit(groups["train"])
    radii = intervals(groups["calibration"],w,params)
    report = evaluate(groups["test"],w,params,radii)
    q = report["by_quality"]["all"]
    comparisons = (q["persistence"],q["equal_telemetry_physics"],q["locked_ridge"])
    report["eligibility"] = dict(state="NOT_PROMOTED",authority="none",
        hybrid_improves_all_three_by_five_percent=all(
            q["uncertain_hybrid"]["normalized_mae"]<=.95*c["normalized_mae"] for c in comparisons),
        hybrid_coverage_at_least_90_percent=report["hybrid_interval_coverage"]>=.90,
        human_acceptance="not_requested; research only")
    return dict(schema=SCHEMA,reference_commit=BASE,locked_weights_sha256=PRIOR_WEIGHTS,
         dataset=dict(missions=manifests,anchors=list(ANCHORS),horizons=list(data.HORIZONS),
                      rows_sha256={k:sha(rows) for k,rows in groups.items()},
                      family_groups={k:sorted({r["family"] for r in rows}) for k,rows in groups.items()}),
         residual_weights_sha256=sha(params),interval_radii=radii,results=report)


def sha(obj):
    return model.fingerprint(model.encode(obj))
