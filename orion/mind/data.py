"""Deterministic synthetic dataset and matched, advisory-only simulation baselines."""
from dataclasses import asdict, dataclass, replace
from math import cos, pi, sin
from random import Random

from orion.breath import control as bc, model as b
from orion.garden import ecologist as e, model as m
from orion.mission import digest

SCHEMA = "orion.first-mind.dataset.v1"
GENERATOR_VERSION = "1.0.0"
SIMULATOR_REVISION = "ddf8f4fdc9dc8abcb882e975ce802cabcc4d30eb"
HORIZONS = (6, 24, 72, 168)
TARGETS = (
    "unmet_metabolism_eta_h", "food_reserve_mol", "atmospheric_imbalance_fraction",
    "habitat_o2_kpa", "habitat_co2_kpa", "min_battery_kwh", "potable_water_mol",
    "nutrient_buffer_growth_mol", "standing_biomass_mol", "harvested_mol",
    "ecological_stress_fraction",
)
SCALES = (72.0, 700.0, 1.0, 21.0, 1.5, 40.0, 10000.0, 1200.0, 200.0, 100.0, 1.0)
SIGNALS = (
    "food_reserve_mol", "habitat_o2_kpa", "habitat_co2_kpa", "service_o2_kpa",
    "service_co2_kpa", "habitat_pressure_kpa", "service_pressure_kpa", "battery_kwh",
    "potable_water_mol", "nutrient_buffer_growth_mol", "standing_biomass_mol",
    "habitat_temperature_k", "service_temperature_k", "harvested_last_h_mol",
    "unmet_metabolism_last_h",
)
FEATURES = SIGNALS + tuple(
    f"{name}_mean_hourly_delta_{window}h" for window in (6, 24) for name in SIGNALS[:-2]
) + ("harvest_rate_6h_mol_h", "hour_sin", "hour_cos") + tuple("mode_"+name for name in m.MODES)
ANCHORS = (24, 78, 120, 162, 237, 348, 480)

# Schedule parameters are generator metadata only. No scenario or planned fault
# values become feature inputs or future information for the baselines.
FAMILIES = (
    ("train", "reference", 4),
    ("train", "crop_loss", 4),
    ("train", "nutrient_lock", 4),
    ("train", "pump_derate", 4),
    ("train", "short_dim", 4),
    ("validation", "photo_derate", 3),
    ("validation", "cooling_derate", 3),
    ("validation", "substrate_imbalance", 3),
    ("test", "novel_reserves", 3),
    ("test", "drifting_sensor", 3),
    ("test", "missing_telemetry", 3),
    ("test", "long_dark", 3),
    ("test", "respiration_shock", 3),
    ("test", "power_collapse", 3),
    ("test", "compound_unknown", 3),
)

@dataclass(frozen=True)
class Mission:
    id: str
    split: str
    family: str
    seed: int
    mode: str
    initial_multipliers: dict
    hours: int
    start: int
    stop: int
    fault: m.Fault

    def bias(self, tick):
        if self.family != "drifting_sensor" or not self.start <= tick < self.stop:
            return 0.0
        return min(75.0, (tick-self.start+1)*1.75)

    def fault_at(self, tick):
        return replace(self.fault, co2_bias_mol=self.bias(tick)) if self.start <= tick < self.stop else m.Fault()


def missions():
    result = []
    for group, (split, family, count) in enumerate(FAMILIES):
        for i in range(count):
            seed = 36900+group*1009+i*137
            rng = Random(seed)
            multipliers = {name: round(.75 + .5*rng.random(), 7)
                           for name in ("food", "water", "nutrients", "biomass", "atmosphere")}
            if family == "novel_reserves":
                multipliers.update(food=(.31, 1.55, .47)[i], water=(.34, 1.7, .59)[i],
                                   nutrients=(.028, .12, .065)[i], biomass=(.41, 1.48, .62)[i],
                                   atmosphere=(.67, 1.30, .72)[i])
            if family == "nutrient_lock":
                multipliers["nutrients"] *= .12
            start = 90 + int(34*rng.random())
            severity = rng.random()
            d = dict(
                crop_loss=(m.Fault(crop=.06+.21*severity), 22),
                nutrient_lock=(m.Fault(nutrient_lock=.55+.4*severity), 84),
                pump_derate=(m.Fault(circulation=.15+.32*severity), 80),
                short_dim=(m.Fault(light=.15+.35*severity), 30),
                photo_derate=(m.Fault(photo=.15+.25*severity), 75),
                cooling_derate=(m.Fault(cooling=.1+.3*severity), 68),
                substrate_imbalance=(m.Fault(microbe_target=.1+.2*severity), 86),
                drifting_sensor=(m.Fault(), 185),
                missing_telemetry=(m.Fault(), 190),
                long_dark=(m.Fault(light=0), 190),
                respiration_shock=(m.Fault(respiration=3+2*severity, microbe_target=2.6), 127),
                power_collapse=(m.Fault(solar=.05+.12*severity), 154),
                compound_unknown=(m.Fault(crop=.12, light=.26, circulation=.45, solar=.2,
                                         cooling=.32, respiration=3.7), 92),
            )
            fault, duration = d.get(family, (m.Fault(), 0))
            mode = ("hybrid", "bioregenerative", "stored")[i%3] if family in (
                "reference", "novel_reserves", "missing_telemetry", "drifting_sensor", "power_collapse"
            ) else ("hybrid", "bioregenerative")[i%2]
            hours = 1008 if family in ("novel_reserves", "compound_unknown") and i==2 else 648
            result.append(Mission(f"{split}-{seed}", split, family, seed, mode,
                                  multipliers, hours, start, start+duration, fault))
    return tuple(result)


def _initial(spec):
    w = m.initial()
    s, g, f = w.breath, w.garden, spec.initial_multipliers
    zones = tuple(replace(z, gas=b.change(z.gas, b.O2, z.gas[b.O2]*(f["atmosphere"]-1)))
                  for z in s.zones)
    s = replace(s, zones=zones, food=b.mix(C6H12O6=s.food[b.GLUCOSE]*f["food"]),
                potable=b.mix(H2O=s.potable[b.H2O]*f["water"]), battery_kwh=min(120., 100*f["water"]))
    g = replace(g, standing=g.standing*f["biomass"], emergency=g.emergency*f["food"],
                mineral_n=g.mineral_n*f["nutrients"], mineral_p=g.mineral_p*f["nutrients"])
    s.validate()
    return m.World(s,g)


def _measure(world, bias_mol):
    # Synthetic sensor drift affects the service CO2 reading only; this also
    # changes calculated service total pressure. Do not drop or fabricate labels.
    s, g = world.breath, world.garden
    h, v = s.zones
    return world if not bias_mol else m.World(
        replace(s, zones=(h, replace(v, gas=b.change(v.gas,b.CO2,bias_mol)))), g)


def _transition(w, mode, f, lamp_fraction=1.0):
    intent, _ = e.propose(w,mode,f.co2_bias_mol)
    if lamp_fraction != 1.0:
        intent = replace(intent, action=replace(intent.action,lamp=lamp_fraction*intent.action.lamp))
    ok, _ = e.admit(w,mode,intent,hold=f.hold)
    return m.advance(w,mode,intent.action if ok else m.Action(),f)


def _is_unmet(flow):
    return flow["respiration_glucose_mol"] < m.FOOD_DEMAND-1e-9


def _ecological_stress(w, mode):
    return mode != "stored" and (
        w.garden.standing < 40 or _nutrient(w.garden) < 24 or not .5 <= w.garden.microbe_activity <= 1.5)


def _atmospheric_imbalance(world):
    return any(not .85<=z["pressure_ratio"]<=1.15 or not .8<=z["o2_ratio"]<=1.2
               or z["co2_kpa"]>1.5 or abs(z["temperature_delta_k"])>8
               for z in bc.indicators(world.breath).values())


def _food(w):
    return w.breath.food[b.GLUCOSE]+w.garden.edible+w.garden.emergency


def _nutrient(g):
    return min(g.mineral_n/m.N_RATE, g.mineral_p/m.P_RATE)


def _signals(w, last_flow):
    s, g = w.breath, w.garden
    h, v = s.zones
    return (
        _food(w), h.partial_kpa(b.O2), h.partial_kpa(b.CO2), v.partial_kpa(b.O2), v.partial_kpa(b.CO2),
        h.pressure_kpa, v.pressure_kpa, s.battery_kwh, s.potable[b.H2O], _nutrient(g), g.standing,
        h.temperature_k, v.temperature_k, last_flow["harvest_mol"], float(_is_unmet(last_flow)),
    )


def _encode(current, history, tick, mode, harvest_rate):
    phase = 2*pi*(tick%24)/24
    slopes = [(v-old)/span for span in (6,24)
              for v, old in zip(current[:-2],history[tick-span][:-2],strict=True)]
    return _quantize((*current,*slopes,harvest_rate,sin(phase),cos(phase),
                      *(float(mode==key) for key in m.MODES)))


def _quantize(values):
    # Fixed decimal export precision, not a claim of cross-runtime bitwise
    # equality of the underlying simulator or equal physical accuracy.
    return [(0.0 if abs(x) < 5e-9 else round(float(x),8)) for x in values]


def _target(trajectory, mode):
    # A trajectory consists of post-step state and corresponding hour's flow.
    w, _ = trajectory[-1]
    s,g = w.breath,w.garden
    horizon = len(trajectory)
    return _quantize((
        next((i for i,(_,flow) in enumerate(trajectory,1) if _is_unmet(flow)),horizon+1),
        _food(w), sum(_atmospheric_imbalance(v) for v,_ in trajectory)/horizon,
        s.zones[0].partial_kpa(b.O2), s.zones[0].partial_kpa(b.CO2),
        min(v.breath.battery_kwh for v,_ in trajectory), s.potable[b.H2O], _nutrient(g), g.standing,
        sum(flow["harvest_mol"] for _,flow in trajectory),
        sum(_ecological_stress(v,mode) for v,_ in trajectory)/horizon,
    ))


def _rollout(world, mode, horizon, lamp_fraction=1.0):
    traj = []
    for _ in range(horizon):
        world, flow = _transition(world,mode,m.Fault(),lamp_fraction)
        traj.append((world,flow))
    return traj


def _trace(spec):
    w = _initial(spec)
    trace = [(w, {"respiration_glucose_mol":m.FOOD_DEMAND,"harvest_mol":0.0})]
    for _ in range(spec.hours):
        w, flow = _transition(w,spec.mode,spec.fault_at(w.breath.tick))
        trace.append((w,flow))
    return trace


def _persistence(w, current, mode, horizon, harvest_rate):
    return _quantize((1 if current[-1] else horizon+1, current[0], _atmospheric_imbalance(w),
                      current[1], current[2], current[7], current[8], current[9], current[10],
                      harvest_rate*horizon, _ecological_stress(w, mode)))


def _mission_rows(spec, trace):
    # State at mission clock t follows the physical tick t-1. The same clock
    # indexes the observations and future interval (t+1 ... t+H).
    observed = [_measure(w, spec.bias(i-1)) for i,(w,_) in enumerate(trace)]
    readings = [_signals(w,flow) for w,(_,flow) in zip(observed,trace,strict=True)]
    for tick in ANCHORS:
        if spec.family == "missing_telemetry" and spec.start <= tick < spec.stop+24:
            x, forecast, rate = None, None, None  # recent lag history can be missing too
        else:
            rate = sum(readings[i][-2] for i in range(tick-5,tick+1))/6
            x = _encode(readings[tick],readings,tick,spec.mode,rate)
            forecast = _rollout(observed[tick],spec.mode,max(HORIZONS))
        for h in HORIZONS:
            yield dict(split=spec.split,mission=spec.id,family=spec.family,tick=tick,horizon=h,x=x,
                       y=_target(trace[tick+1:tick+1+h],spec.mode),
                       persistence=_persistence(observed[tick],readings[tick],spec.mode,h,rate)
                       if x is not None else None,
                       physics=_target(forecast[:h],spec.mode) if forecast is not None else None)


def generate():
    """Return manifest and rows, ordered by mission allocation, clock and horizon."""
    rows, provenance = [], []
    for spec in missions():
        trace = _trace(spec)
        exported = list(_mission_rows(spec,trace))
        rows.extend(exported)
        provenance.append(dict(asdict(spec), initial_state_sha256=digest(asdict(trace[0][0])),
                               final_state_sha256=digest(asdict(trace[-1][0])),
                               mission_rows_sha256=digest(exported), rows=len(exported)))
    manifest = dict(
        schema=SCHEMA,generator_version=GENERATOR_VERSION,
        simulator_revision=SIMULATOR_REVISION,horizons_h=list(HORIZONS),anchor_hours=list(ANCHORS),
        features=list(FEATURES),targets=list(TARGETS),target_scales=list(SCALES),
        mission_count=len(provenance),mission_hours=sum(x["hours"] for x in provenance),row_count=len(rows),
        row_sha256=digest(rows), missions=provenance,
        splits={split:dict(families=[family for s,family,_ in FAMILIES if s==split],
                           mission_count=sum(count for s,_,count in FAMILIES if s==split),
                           row_count=sum(row["split"]==split for row in rows),
                           missing_rows=sum(row["split"]==split and row["x"] is None for row in rows))
                for split in ("train","validation","test")},
        assumptions={
            "clock":"Features at t; targets over post-step observations at t+1 through t+H inclusive.",
            "eta":"First hour 1..H with respiration shortfall; H+1 is right-censored, not a predicted event time.",
            "atmosphere":"Fraction of future hours with any First Breath experimental zone imbalance.",
            "oxygen":"Terminal habitat O2 partial pressure in kPa; not a physiological-risk model.",
            "power":"Future minimum battery kWh is a proxy for contention; not unmet load or a safety bound.",
            "nutrients":"Minimum of N/P inventory divided by fixed Garden formation coefficients.",
            "ecology":"Fraction of hours with synthetic low biomass, nutrients or decomposer imbalance; always zero in stored mode.",
            "gap":"Missing rows abstain for every forecast; no interpolation from future observations.",
            "physics":"Nominal Garden roll-forward has the full current simulator state except biased service CO2, advantage over telemetry-only models; no future fault knowledge.",
            "persistence":"Hold levels/status and repeat trailing harvest rate; next-hour metabolic shortfall if last measured hour was unmet, otherwise right-censored.",
            "drift":"Service CO2 observation ramps 1.75 mol/h to a 75 mol cap inside the declared window; also influences existing deterministic Garden advice.",
            "identity":"No split, mission, seed, scenario, future fault, or dataset labels are input features.",
            "authority":"Synthetic simulation data; no execution authority or physical validation.",
        })
    return manifest, rows


def counterfactual(mission_id, tick, horizon):
    """Evaluate one fixed simulated lamp reduction; emits observations, never controls."""
    if (type(mission_id) is not str or type(tick) is not int or tick not in ANCHORS
            or type(horizon) is not int or horizon not in HORIZONS):
        raise ValueError("unsupported scenario, clock or horizon")
    spec = next((s for s in missions() if s.id==mission_id),None)
    if spec is None or spec.mode == "stored" or (spec.family=="missing_telemetry"
                                                and spec.start<=tick<spec.stop+24):
        raise ValueError("unsupported scenario or missing telemetry")
    w = _initial(spec)
    for _ in range(tick):
        w,_ = _transition(w,spec.mode,spec.fault_at(w.breath.tick))
    w = _measure(w,spec.bias(tick-1))
    ref = _target(_rollout(w,spec.mode,horizon),spec.mode)
    alt = _target(_rollout(w,spec.mode,horizon,.5),spec.mode)
    return dict(schema="orion.first-mind.counterfactual.v1",mission=spec.id,tick=tick,
                horizon=horizon,reason="nominal Garden roll-forward; no future fault model",
                nominal=dict(zip(TARGETS,ref,strict=True)),half_lamp=dict(zip(TARGETS,alt,strict=True)),
                change=dict(zip(TARGETS,_quantize(b-a for a,b in zip(ref,alt,strict=True)),strict=True)),
                forecast_type="deterministic_simulation_not_trained",execution_authority=False)
