"""Conservative synthetic transfers coupled to the unchanged First Breath plant."""
from dataclasses import dataclass, replace
from math import fsum
from orion.breath import model as b

MODES = ("stored", "bioregenerative", "hybrid")
N_RATE, P_RATE = 0.035, 0.008
PHOTO_MAX, LAMP_KWH, WATER_UPTAKE = 16.0, 0.20, 16.0
BATTERY_FLOOR = 18.0
FOOD_DEMAND = 8.0

@dataclass(frozen=True)
class Garden:
    standing: float = 240.0
    edible: float = 0.0
    detritus: float = 15.0
    seeds: float = 50.0
    emergency: float = 300.0
    mineral_n: float = 300.0
    mineral_p: float = 60.0
    bound_n: float = 0.0
    bound_p: float = 0.0
    root_water: float = 25.0
    microbe_activity: float = 1.0
    water_delta: float = 0.0
    organic_delta: float = 0.0

@dataclass(frozen=True)
class World:
    breath: b.State
    garden: Garden

@dataclass(frozen=True)
class Fault:
    crop: float = 0.0
    light: float = 1.0
    nutrient_lock: float = 0.0
    circulation: float = 1.0
    microbe_target: float = 1.0
    respiration: float = 1.0
    photo: float = 1.0
    contamination: float = 0.0
    co2_bias_mol: float = 0.0
    solar: float = 1.0
    cooling: float = 1.0
    hold: bool = False

@dataclass(frozen=True)
class Action:
    lamp: float = 0.0
    harvest: float = 0.0

def initial():
    s = b.initial()
    g = Garden()
    return World(replace(s, food=b.change(s.food, b.GLUCOSE, -g.emergency),
                         potable=b.change(s.potable, b.H2O, -g.root_water)), g)

def photo_limit(s, g, lamp, efficiency, nutrients, circulation, light):
    zone = s.zones[1]
    temp_factor = max(0.0, 1 - abs(zone.temperature_k - 295) / 28)
    energy = min(max(0.0, s.battery_kwh - BATTERY_FLOOR), lamp * PHOTO_MAX * LAMP_KWH)
    return min(energy / LAMP_KWH * efficiency * light * temp_factor,
               g.standing * 0.09, zone.gas[b.CO2] / 6, g.root_water / 6,
               g.mineral_n * nutrients / N_RATE,
               g.mineral_p * nutrients / P_RATE) * circulation

def biology(s, g, a, f):
    """Apply one bounded transfer pass; no physical or external biology."""
    v = s.zones[1]
    gas = v.gas
    standing, edible, waste, seed = g.standing, g.edible, g.detritus, g.seeds
    root, n, p, bn, bp = g.root_water, g.mineral_n, g.mineral_p, g.bound_n, g.bound_p
    # Stress is a stock transfer. 'Contamination' is a scalar impairment,
    # not an organism or contamination-control model.
    died = standing * max(f.crop, f.contamination * 0.04)
    spoil = edible * f.contamination * 0.06
    standing -= died
    edible -= spoil
    waste += died + spoil
    reseeded = min(seed, 12.0) if standing < 18 and f.crop == 0 and f.contamination < 0.5 else 0.0
    seed -= reseeded
    standing += reseeded
    uptake = min(WATER_UPTAKE * f.circulation, s.potable[b.H2O], max(0.0, 42 - root))
    root += uptake
    water = b.change(s.potable, b.H2O, -uptake)
    vapor = min(root, 3.0 * f.circulation) if standing > 0 else 0.0
    root -= vapor
    gas = b.change(gas, b.H2O, vapor)
    condensation = min(max(0.0, gas[b.H2O] - 50), 4 * f.circulation)
    gas = b.change(gas, b.H2O, -condensation)
    wastewater = b.change(s.wastewater, b.H2O, condensation)
    activity = 0.88 * g.microbe_activity + 0.12 * f.microbe_target
    # Bound all oxidations by available oxygen and substrate.
    plant_resp = min(standing, gas[b.O2] / 6, 0.0018 * standing * f.respiration)
    standing -= plant_resp
    decomp = min(waste, (gas[b.O2] - 6 * plant_resp) / 6, 1.3 * activity)
    # Small floating-point cancellation cannot create negative flow.
    decomp = max(0.0, decomp)
    fraction = decomp / waste if waste else 0
    recycled_n, recycled_p = bn * fraction, bp * fraction
    n += recycled_n
    p += recycled_p
    bn -= recycled_n
    bp -= recycled_p
    waste -= decomp
    oxidized = plant_resp + decomp
    gas = b.change(b.change(gas, b.O2, -6 * oxidized), b.CO2, 6 * oxidized)
    root += 6 * oxidized

    lamp_energy = min(max(0.0, s.battery_kwh - BATTERY_FLOOR),
                      a.lamp * PHOTO_MAX * LAMP_KWH) * f.light
    staged = replace(s, zones=(s.zones[0], replace(v, gas=gas)))
    staged_g = replace(g, standing=standing, mineral_n=n, mineral_p=p, root_water=root)
    growth = photo_limit(staged, staged_g, a.lamp, f.photo * (1-f.contamination),
                         1-f.nutrient_lock, f.circulation, f.light)
    gas = b.change(b.change(gas, b.CO2, -6 * growth), b.O2, 6 * growth)
    root -= 6 * growth
    n_used, p_used = growth * N_RATE, growth * P_RATE
    # N and P are auxiliary elemental tracers, all bound in nonedible
    # biomass/waste. Formation and recovery do not model molecular nutrients.
    n -= n_used
    p -= p_used
    bn += n_used
    bp += p_used
    edible += 0.79 * growth
    standing += 0.08 * growth
    waste += 0.13 * growth
    # Limit mature stock via an explicit senescence transfer.
    senesced = min(standing, max(0.0, (standing - 260.0) * 0.15))
    standing -= senesced
    waste += senesced
    harvest = min(edible, a.harvest)
    edible -= harvest
    # An explicit sensible-heat input links lamp use to the existing heat ledger.
    # Chemical/latent heat is not covered. No thermodynamic efficiency asserted.
    lamp_heat = 1800 * lamp_energy
    s = replace(s, zones=(s.zones[0], replace(v, gas=gas, heat_kj=v.heat_kj+lamp_heat)),
                potable=water, wastewater=wastewater,
                food=b.change(s.food, b.GLUCOSE, harvest),
                battery_kwh=s.battery_kwh-lamp_energy, consumed_kwh=s.consumed_kwh+lamp_energy,
                thermal_input_kj=s.thermal_input_kj+lamp_heat)
    g = replace(g, standing=standing, edible=edible, detritus=waste, seeds=seed,
                mineral_n=n, mineral_p=p, bound_n=bn, bound_p=bp, root_water=max(0.0, root),
                microbe_activity=activity, water_delta=g.water_delta+6*(oxidized-growth),
                organic_delta=g.organic_delta+growth-oxidized)
    return s, g, dict(growth_mol=growth, harvest_mol=harvest, decomposed_mol=decomp,
                      standing_loss_mol=died, spoiled_mol=spoil, reseeded_mol=reseeded, senesced_mol=senesced,
                      plant_respiration_mol=plant_resp, nutrient_n_uptake_mol=n_used, nutrient_p_uptake_mol=p_used,
                      nutrient_n_recovered_mol=recycled_n, nutrient_p_recovered_mol=recycled_p,
                      root_water_uptake_mol=uptake, transpiration_mol=vapor, recovered_water_mol=condensation,
                      photosynthetic_o2_mol=6*growth, respiratory_o2_mol=6*oxidized,
                      garden_kwh=lamp_energy, lamp_heat_kj=lamp_heat)

def advance(w, mode, action, fault):
    if mode not in MODES or type(action) is not Action or not all(
        b.finite_nonnegative(x) and x <= bound for x, bound in ((action.lamp, 1), (action.harvest, 8))
    ):
        raise ValueError("invalid simulated controls")
    # Faults are synthetic input, but malformed factors still fail closed.
    fractions = ("crop","light","nutrient_lock","circulation","photo","contamination","solar","cooling")
    if type(fault) is not Fault or any(not b.finite_nonnegative(getattr(fault,k)) or getattr(fault,k)>1
                                      for k in fractions):
        raise ValueError("invalid simulated fault")
    for val, upper in ((fault.microbe_target,3),(fault.respiration,5),(abs(fault.co2_bias_mol),100)):
        if not b.finite_nonnegative(val) or val > upper: raise ValueError("invalid simulated fault")
    s, g = w.breath, w.garden
    if mode == "stored":
        bio = dict.fromkeys(("growth_mol","harvest_mol","decomposed_mol","standing_loss_mol",
                              "spoiled_mol","reseeded_mol","senesced_mol","plant_respiration_mol",
                              "nutrient_n_uptake_mol","nutrient_p_uptake_mol","nutrient_n_recovered_mol",
                              "nutrient_p_recovered_mol","root_water_uptake_mol","transpiration_mol",
                              "recovered_water_mol","photosynthetic_o2_mol","respiratory_o2_mol",
                              "garden_kwh","lamp_heat_kj"), 0.0)
    else:
        s, g, bio = biology(s, g, action, fault)
    # An independent reserve only fills an immediate shortage; release uses the
    # known same-step oxygen bound so fuel is not stranded in the regular store.
    emergency = min(g.emergency, max(0.0, min(FOOD_DEMAND, s.zones[0].gas[b.O2]/6)-s.food[b.GLUCOSE]))
    g = replace(g, emergency=g.emergency-emergency)
    s = replace(s, food=b.change(s.food, b.GLUCOSE, emergency))
    # Comparison profiles share mixing/water/cooling. Chemical oxygen/carbon
    # processing is enabled for stored/hybrid, disabled in biological mode.
    use_chemical = mode != "bioregenerative"
    service = s.zones[1]
    # Installed First Breath limits remain intact. 6000 kJ matches its
    # nominal injected heat; feedback prevents constant excess cooling.
    cooling = min(10000,max(0,6000+700*(service.temperature_k-295)))
    # 96 mol water supplies 48 mol O2, the reference full crew demand.
    # State feedback avoids a persistent surplus; coefficients are synthetic.
    oxygen_feed = min(130,max(0,96+.16*(3000-service.gas[b.O2])))
    mech = b.Action(.75, min(75,max(0,service.gas[b.CO2]-12)) if use_chemical else 0,
                    oxygen_feed if use_chemical else 0, 20 if use_chemical else 0, 118, cooling)
    result = b.step(s, mech, b.Fault(solar=fault.solar, cooling=fault.cooling))
    flux = result.flows
    g = replace(g, organic_delta=g.organic_delta-flux["respiration_glucose_mol"],
                water_delta=g.water_delta+6*flux["respiration_glucose_mol"]-
                flux["electrolysis_water_mol"]+2*flux["sabatier_co2_mol"])
    for key, value in vars(g).items():
        if key not in ("organic_delta", "water_delta") and not b.finite_nonnegative(value):
            raise ArithmeticError("invalid garden pool: "+key)
    return World(result.state, g), dict(flux, **bio, emergency_food_released_mol=emergency)

def balances(w):
    s, g = w.breath, w.garden
    breath = b.balances(s)
    extra_organic = fsum((g.standing,g.edible,g.detritus,g.seeds,g.emergency))
    water = fsum((g.root_water, s.potable[b.H2O], s.wastewater[b.H2O],
                  s.reject[b.H2O], s.external[b.H2O], *(z.gas[b.H2O] for z in s.zones)))
    return dict(breath, carbon_mol=breath["carbon_mol"]+6*extra_organic,
                hydrogen_mol=breath["hydrogen_mol"]+12*extra_organic+2*g.root_water,
                oxygen_mol=breath["oxygen_mol"]+6*extra_organic+g.root_water,
                nitrogen_mol=breath["nitrogen_mol"]+g.mineral_n+g.bound_n,
                phosphorus_mol=g.mineral_p+g.bound_p,
                water_net_mol=water-g.water_delta,
                organic_net_glucose_mol=extra_organic+s.food[b.GLUCOSE]-g.organic_delta)
