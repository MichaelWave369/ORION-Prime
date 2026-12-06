"""Small deterministic inventory twin. All masses in kg, energy in kWh, ticks in hours."""
from dataclasses import dataclass, fields, replace
from math import isfinite

@dataclass(frozen=True)
class State:
    tick: int = 0
    oxygen: float = 180.0
    co2: float = 5.0
    oxygen_reserve: float = 1400.0
    captured_co2: float = 0.0
    water: float = 1800.0
    greywater: float = 0.0
    brine: float = 0.0
    food: float = 9000.0
    biomass: float = 0.0
    waste: float = 0.0
    battery: float = 100.0
    vented_oxygen: float = 0.0
    external_energy: float = 0.0
    used_energy: float = 0.0
    unmet_food: float = 0.0
    unmet_water: float = 0.0
    unmet_oxygen: float = 0.0

    def validate(self):
        if type(self.tick) is not int or self.tick < 0:
            raise ValueError("invalid tick")
        for f in fields(self):
            v = getattr(self, f.name)
            if not isfinite(v) or v < 0:
                raise ValueError(f"invalid inventory: {f.name}")

@dataclass(frozen=True)
class Action:
    oxygen: float = 1.3
    scrub: float = 1.7
    recycle: float = 5.0
    grow: float = 0.0

@dataclass(frozen=True)
class Fault:
    oxygen_sink: float = 0.0
    scrub_available: float = 1.0
    solar_available: float = 1.0
    recycle_available: float = 1.0
    sensor_bias: float = 0.0
    sensor_missing: bool = False
    sensor_common_bias: float = 0.0
    crop_available: float = 1.0
    executive_down: bool = False

def step(s: State, a: Action, f: Fault = Fault(), crew: int = 36) -> State:
    """Synthetic hourly inventory accounting, not a gas/thermal or biological design model."""
    s.validate()
    if type(crew) is not int or not 1 <= crew <= 100:
        raise ValueError("invalid crew")
    for x, maximum in zip((a.oxygen,a.scrub,a.recycle,a.grow),(2.0,3.0,8.0,1.0)):
        if not isfinite(x) or not 0 <= x <= maximum:
            raise ValueError("invalid action")
    for x in (f.scrub_available,f.solar_available,f.recycle_available,f.crop_available):
        if not isfinite(x) or not 0 <= x <= 1:
            raise ValueError("invalid availability")
    if not isfinite(f.oxygen_sink) or f.oxygen_sink < 0:
        raise ValueError("invalid sink")
    # Solar and battery explicitly account for curtailed generation.
    generated = min(10.0*f.solar_available, 120.0-s.battery) if s.battery <= 120 else 0
    available = s.battery + generated
    base = min(available, 2.0)
    available -= base
    def powered(request, rate, cap):
        nonlocal available
        actual = min(request, cap, available/rate)
        available = max(0.0, available-actual*rate)
        return actual
    makeup = powered(a.oxygen, 0.5, s.oxygen_reserve)
    scrub = powered(a.scrub*f.scrub_available, 0.8, s.co2 + crew/24)
    demand_o = crew*0.84/24
    consumed_o = min(s.oxygen+makeup, demand_o)
    oxygen = s.oxygen+makeup-consumed_o
    sink = min(oxygen, f.oxygen_sink)
    oxygen -= sink
    co2 = s.co2 + crew/24 - scrub
    demand_w = crew*3/24
    water_used = min(s.water, demand_w)
    reclaimed = powered(a.recycle*f.recycle_available, 0.3, s.greywater+water_used)
    demand_food = crew*0.62/24
    eaten = min(s.food, demand_food)
    grown = powered(a.grow*f.crop_available, 2.0, s.waste+eaten)
    # Toy biomass transfer; not stoichiometric photosynthesis.
    harvested = min(s.biomass, 0.2)
    result = replace(s, tick=s.tick+1, oxygen=oxygen, co2=co2,
        oxygen_reserve=s.oxygen_reserve-makeup, captured_co2=s.captured_co2+scrub,
        water=s.water-water_used+0.98*reclaimed, greywater=s.greywater+water_used-reclaimed,
        brine=s.brine+0.02*reclaimed, food=s.food-eaten+harvested,
        biomass=s.biomass-harvested+grown, waste=s.waste+eaten-grown,
        battery=available, vented_oxygen=s.vented_oxygen+sink,
        external_energy=s.external_energy+generated, used_energy=s.used_energy+s.battery+generated-available,
        unmet_food=s.unmet_food+(demand_food-eaten), unmet_water=s.unmet_water+(demand_w-water_used),
        unmet_oxygen=s.unmet_oxygen+(demand_o-consumed_o))
    result.validate()
    return result

def balances(s: State, crew: int = 36):
    """Accounting identities. Gas exchange with crew is explicitly external to toy inventories."""
    return {
        "oxygen": s.oxygen+s.oxygen_reserve+s.vented_oxygen+s.tick*crew*0.84/24-s.unmet_oxygen,
        "carbon_dioxide": s.co2+s.captured_co2-s.tick*crew/24,
        "water": s.water+s.greywater+s.brine,
        "organic_inventory": s.food+s.biomass+s.waste,
        "energy": s.battery+s.used_energy-s.external_energy,
    }
