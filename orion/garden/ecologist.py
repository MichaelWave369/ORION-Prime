"""Advisory forecasts and separate deterministic simulation admission."""
from dataclasses import asdict, dataclass, replace
from orion.breath import model as b
from orion.mission import digest
from .model import Action, BATTERY_FLOOR, FOOD_DEMAND, LAMP_KWH, MODES, N_RATE, PHOTO_MAX, P_RATE, photo_limit

ISSUER = "garden-ecologist"

@dataclass(frozen=True)
class Intent:
    issuer: str
    tick: int
    snapshot: str
    mode: str
    action: Action

def snapshot(world):
    return digest(asdict(world))

def propose(world, mode, observed_co2_bias_mol=0.0):
    s, g = world.breath, world.garden
    z = s.zones[1]
    apparent = max(0, z.gas[b.CO2]+observed_co2_bias_mol)
    view = replace(s, zones=(s.zones[0], replace(z, gas=b.change(z.gas,b.CO2,apparent-z.gas[b.CO2]))))
    # Forecast different hypothetical uptake and photosynthetic efficiency.
    # One-step envelopes, not calibrated probabilities or fault oracle inputs.
    lit = s.tick % 24 in range(16) and mode != "stored"
    candidates = []
    for light in ((0.0, .5, 1.0) if lit else (0.0,)):
        # One-step forecast adds a bounded projected water and CO2 inflow;
        # realized growth always uses the actual conserved stocks.
        predicted = replace(g, root_water=g.root_water +
                            min(16.0, max(0, 42-g.root_water), s.potable[b.H2O]))
        estimates = [photo_limit(view, predicted, light, eff, 1, 1, 1) for eff in (.65,1.0)]
        low, high = estimates
        harvest = min(FOOD_DEMAND, max(0, FOOD_DEMAND-s.food[b.GLUCOSE]),
                      g.edible+.79*low) if mode != "stored" else 0.0
        lamp_energy = min(max(0, s.battery_kwh-BATTERY_FLOOR), light*PHOTO_MAX*LAMP_KWH)
        # Favor food growth under downside assumptions, penalize near-reserve
        # electricity, and avoid wasting energy when the projected marginal gain is zero.
        marginal_power_cost = 0.08 + (0.45 if s.battery_kwh < 30 else 0)
        score = .79*low-lamp_energy*marginal_power_cost
        candidates.append((score, -light, Action(light, harvest), low, high, lamp_energy))
    _, _, action, low, high, cost = max(candidates, key=lambda q: (q[0],q[1]))
    flags = []
    if g.standing < 40: flags.append("low_standing_biomass")
    if g.mineral_n < 10*N_RATE or g.mineral_p < 10*P_RATE: flags.append("low_available_nutrients")
    if s.battery_kwh < 30: flags.append("competing_electrical_demands")
    if lit and high < 2: flags.append("low_projected_regeneration")
    if s.food[b.GLUCOSE]+g.edible+g.emergency < 24*FOOD_DEMAND: flags.append("less_than_24h_buffer_without_growth")
    if g.microbe_activity < .5 or g.microbe_activity > 1.5: flags.append("decomposer_imbalance")
    report = dict(horizon_h=1, biomass_growth_mol_interval=[low,high],
                  projected_edible_production_mol_interval=[.79*low,.79*high],
                  projected_standing_mol_interval=[g.standing+.08*low,g.standing+.08*high],
                  projected_n_remaining_mol_interval=[max(0,g.mineral_n-N_RATE*high),max(0,g.mineral_n-N_RATE*low)],
                  projected_p_remaining_mol_interval=[max(0,g.mineral_p-P_RATE*high),max(0,g.mineral_p-P_RATE*low)],
                  scheduled_harvest_mol=action.harvest, projected_lamp_kwh=cost,
                  observed_service_co2_mol=apparent, imbalance_flags=flags,
                  uncertainty="illustrative efficiency envelope; ignores unobserved faults and niche response")
    return Intent(ISSUER, s.tick, snapshot(world), mode, action), report

def admit(world, mode, intent, *, hold=False):
    """Admission is pure and limited to the serialized simulation tick."""
    if hold: return False, "manual_hold"
    if type(intent) is not Intent or intent.issuer != ISSUER: return False, "issuer"
    if type(intent.tick) is not int or intent.tick != world.breath.tick: return False, "stale_tick"
    if intent.snapshot != snapshot(world): return False, "snapshot_mismatch"
    if mode not in MODES or intent.mode != mode: return False, "mode_mismatch"
    a = intent.action
    if type(a) is not Action or not all(b.finite_nonnegative(v) and v <= cap
            for v,cap in ((a.lamp,1),(a.harvest,FOOD_DEMAND))):
        return False, "bound"
    if mode == "stored" and a != Action(): return False, "disabled_compartment"
    return True, "simulation_only"
