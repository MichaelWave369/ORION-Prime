"""Integrated fixed-point research habitat, never an operational plant.

Amounts in 1/60000 mol, electrical energy in 1/60000 kWh, and sensible heat
in 1/60000 kJ. Nutrients and contamination are abstract conserved tracers.
Instants use integer minutes. This is a bounded explicit transfer model, not
geometry-resolved flow, thermodynamic calibration, or hardware control.
"""
from collections.abc import Mapping

SCHEMA = "orion.first-temporal-corroboration.simulated-plant.v1"
SCALE = 60_000
FAMILIES = ("atmosphere", "thermal", "water", "power", "ecosystem")
TIMESTEPS = (1, 5, 15, 60)
CAPACITY = 120 * SCALE
SIGNAL_CEILING = 10_000
ZONES = ("habitat", "service")
GAS = ("o2", "n2", "co2", "vapor")
FORCING_DEFAULTS = dict(solar=1000, power_bus=1000, cooling=1000, mixing=1000,
                        scrubber=1000, electrolysis=1000, water_recovery=1000,
                        lamp=1000, nutrients=1000, communications=1000,
                        leak=0, water_contamination=0, crop_damage=0, heat_load=0)
INITIAL_STOCK = dict(habitat_o2=6000, habitat_n2=23000, habitat_co2=20, habitat_vapor=100,
                     service_o2=3000, service_n2=11500, service_co2=10, service_vapor=50,
                     habitat_heat=1_475_000, service_heat=737_500, battery=100,
                     water=19_975, wastewater=0, reject_water=0, root_water=25,
                     food=1500, standing=240, detritus=15, seeds=50, nutrients_n=300,
                     nutrients_p=60, bound_n=0, bound_p=0, captured_co2=0,
                     hydrogen=0, methane=0, contaminant=0,
                     outside_o2=0, outside_n2=0, outside_co2=0, outside_vapor=0)
LEDGERS = ("generation", "consumption", "spill", "heat_added", "heat_rejected",
           "water_reaction_delta", "contaminant_input", "contaminant_removed",
           "unmet_metabolism", "unmet_water", "unmet_power")
_TEMPERATURE_CAPACITY = dict(habitat=5000, service=2500)


def initial():
    return dict(minute=0, **{k: v * SCALE for k, v in INITIAL_STOCK.items()},
                **dict.fromkeys(LEDGERS, 0), communications_age=0)


def rate(hourly_units, minutes, availability=1000):
    """Transfer limit for one interval; floor quantization is at most one stock unit."""
    return hourly_units * SCALE * minutes * availability // 60_000


def _forcing(forcing):
    if not isinstance(forcing, Mapping) or set(forcing) - FORCING_DEFAULTS.keys() or any(
            type(v) is not int or not 0 <= v <= 1000 for v in forcing.values()):
        raise ValueError("invalid synthetic forcing")
    return dict(FORCING_DEFAULTS, **forcing)


def inventories(s):
    gas = {g: sum(s[f"{z}_{g}"] for z in (*ZONES, "outside")) for g in GAS}
    glucose = sum(s[k] for k in ("food", "standing", "detritus", "seeds"))
    co2 = gas["co2"] + s["captured_co2"]
    water = gas["vapor"] + sum(s[k] for k in ("water", "wastewater", "reject_water", "root_water"))
    return dict(C=6*glucose + co2 + s["methane"],
                H=12*glucose + 2*water + 2*s["hydrogen"] + 4*s["methane"],
                O=6*glucose + 2*co2 + water + 2*gas["o2"],
                N=2*gas["n2"], nutrient_n=s["nutrients_n"]+s["bound_n"],
                nutrient_p=s["nutrients_p"]+s["bound_p"],
                water=water, heat=s["habitat_heat"]+s["service_heat"],
                electricity=s["battery"], contaminant=s["contaminant"])


INITIAL = inventories(initial())


def residuals(s):
    now = inventories(s)
    result = {k: now[k]-INITIAL[k] for k in ("C", "H", "O", "N", "nutrient_n", "nutrient_p")}
    result.update(water=now["water"]-INITIAL["water"]-s["water_reaction_delta"],
                  heat=now["heat"]-INITIAL["heat"]-s["heat_added"]+s["heat_rejected"],
                  electricity=now["electricity"]-INITIAL["electricity"]-s["generation"]
                  +s["consumption"]+s["spill"],
                  contaminant=now["contaminant"]-s["contaminant_input"]+s["contaminant_removed"])
    return result


def _below(value, threshold):
    return threshold * 100 // max(1, value)


def _measurement(s, f):
    temps = {z: s[z + "_heat"] // _TEMPERATURE_CAPACITY[z] for z in ZONES}
    pressures = {z: 8314 * temps[z] * sum(s[f"{z}_{g}"] for g in GAS)
                 // ((700 if z == "habitat" else 350) * 1000 * SCALE * SCALE)
                 for z in ZONES}
    # Inherited thresholds represented as ratios around initial stocks or
    # partial-pressure surrogates from the same ideal-gas constants.
    atmospheric = []
    partial_o2 = {}
    partial_co2 = {}
    for z in ZONES:
        volume = 700 if z == "habitat" else 350
        base_pressure = 8314 * 295 * sum(INITIAL_STOCK[z + "_" + g] for g in GAS) // (volume * 1000)
        partial_o2[z] = 8314 * temps[z] * s[z + "_o2"] // (volume * 1000 * SCALE * SCALE)
        partial_co2[z] = 8314 * temps[z] * s[z + "_co2"] // (volume * 1000 * SCALE * SCALE)
        base_o2 = 8314 * 295 * INITIAL_STOCK[z + "_o2"] // (volume * 1000)
        atmospheric.extend((abs(base_pressure - pressures[z])*100_000//(base_pressure*150),
                            abs(base_o2 - partial_o2[z])*100_000//(base_o2*200),
                            partial_co2[z]*100//1500))
    signals = dict(atmosphere=max(atmospheric),
                   thermal=max(abs(t-295*SCALE) for t in temps.values())*100//(8*SCALE),
                   water=max(_below(s["water"], 1000*SCALE), s["contaminant"]*100//(8*SCALE),
                             100 if f.get("unmet_water", 0) else 0),
                   power=max(_below(s["battery"], 5*SCALE), 100 if f.get("unmet_power", 0) else 0),
                   ecosystem=max(_below(s["standing"], 18*SCALE),
                                 100 if f.get("unmet_metabolism", 0) else 0))
    # Cap only the derived display score at empty-stock extremes. Actual stock,
    # raw threshold crossing and all conservation ledgers remain unchanged.
    signals = {name: min(SIGNAL_CEILING, score) for name, score in signals.items()}
    return signals, dict(temperature_scaled_K=temps, pressure_pa=pressures, oxygen_pa=partial_o2,
                         carbon_dioxide_pa=partial_co2, battery_scaled_kwh=s["battery"],
                         potable_scaled_mol=s["water"], biomass_scaled_mol=s["standing"],
                         food_scaled_mol=s["food"], contamination_scaled_tracer=s["contaminant"],
                         communications_age_minutes=s["communications_age"])


class Plant:
    def __init__(self, state=None):
        self._state = initial() if state is None else dict(state)
        self._validate(self._state)

    @property
    def state(self):
        return dict(self._state)

    @staticmethod
    def _validate(s):
        if (set(s) != set(initial()) or any(type(v) is not int for v in s.values())
                or any(v < 0 for k, v in s.items() if k != "water_reaction_delta")
                or s["battery"] > CAPACITY or any(residuals(s).values())):
            raise ValueError("invalid or unbalanced plant state")

    def step(self, end_minute, forcing=None, dt=1):
        if (type(dt) is not int or not 1 <= dt <= 60 or type(end_minute) is not int
                or end_minute != self._state["minute"] + dt or end_minute > 100_000):
            raise ValueError("invalid simulation interval")
        q, s, f = _forcing({} if forcing is None else forcing), self.state, {}
        s["minute"] = end_minute
        supply = rate(16, dt, q["solar"])
        energy = s["battery"] + supply
        bus = rate(18, dt, q["power_bus"])
        used = 0

        def powered(wanted, cost_num, cost_den=1000, quantum=1):
            """Return available extent and account the exact rounded electrical charge."""
            nonlocal used
            affordable = min(bus-used, energy-used)
            extent = min(wanted, affordable * cost_den // cost_num)
            extent = extent // quantum * quantum
            used += (extent*cost_num + cost_den-1)//cost_den
            return extent

        def transfer(a, b, units):
            if units < 0:
                transfer(b, a, -units)
                return
            assert units <= s[a]
            s[a] -= units
            s[b] += units

        base_demand = rate(2, dt)
        served = powered(base_demand, 1000)
        f["unmet_power"] = base_demand - served
        f["unmet_metabolism"] = rate(8, dt)
        crew = min(s["food"], s["habitat_o2"]//6, f["unmet_metabolism"])
        s["food"] -= crew
        s["habitat_o2"] -= 6*crew
        s["habitat_co2"] += 6*crew
        s["wastewater"] += 6*crew
        s["water_reaction_delta"] += 6*crew
        f["unmet_metabolism"] -= crew
        f["respiration_glucose"] = crew

        drink = min(rate(60, dt), s["water"])
        removed = s["contaminant"] * drink // max(1, s["water"])
        s["contaminant"] -= removed
        s["contaminant_removed"] += removed
        transfer("water", "wastewater", drink)
        f["drinking_water"], f["unmet_water"] = drink, rate(60, dt)-drink

        mix = powered(rate(1, dt, q["mixing"]), 1000)
        for g in GAS:
            difference = s["habitat_" + g] - 2*s["service_" + g]
            magnitude = abs(difference) * mix // (6*SCALE)
            transfer("habitat_" + g, "service_" + g, magnitude if difference >= 0 else -magnitude)
        f["mixing_extent"] = mix

        scrub = powered(min(rate(50, dt, q["scrubber"]), s["service_co2"]), 20)
        transfer("service_co2", "captured_co2", scrub)
        # Electrolysis extent must be even fixed-point units for exact O2 yield.
        e = powered(min(rate(90, dt, q["electrolysis"]), s["water"]), 70, quantum=2)
        s["water"] -= e
        s["service_o2"] += e//2
        s["hydrogen"] += e
        s["water_reaction_delta"] -= e
        sab = powered(min(rate(20, dt), s["captured_co2"], s["hydrogen"]//4), 40)
        s["captured_co2"] -= sab
        s["hydrogen"] -= 4*sab
        s["methane"] += sab
        s["water"] += 2*sab
        s["water_reaction_delta"] += 2*sab
        f.update(scrubbed_co2=scrub, electrolyzed_water=e, reduced_carbon=sab)

        water = powered(min(rate(80, dt, q["water_recovery"]), s["wastewater"]), 25)
        returned = water*9//10
        transfer("wastewater", "water", returned)
        transfer("wastewater", "reject_water", water-returned)
        contam = rate(18, dt, q["water_contamination"])
        filtered = min(s["contaminant"], water//25)
        s["contaminant"] += contam - filtered
        s["contaminant_input"] += contam
        s["contaminant_removed"] += filtered
        f.update(water_returned=returned, water_rejected=water-returned,
                 contamination_input=contam, contamination_filtered=filtered)

        transfer("water", "root_water", min(rate(16, dt), s["water"],
                                            max(0, 42*SCALE-s["root_water"])))
        transfer("root_water", "service_vapor", min(rate(3, dt), s["root_water"]))
        transfer("service_vapor", "wastewater", min(rate(4, dt), max(0, s["service_vapor"]-50*SCALE)))
        crop = min(s["standing"], rate(120, dt, q["crop_damage"]))
        transfer("standing", "detritus", crop)
        if s["standing"] < 18*SCALE and not q["crop_damage"]:
            transfer("seeds", "standing", min(s["seeds"], rate(12, dt)))

        detritus_before = s["detritus"]
        rot = min(rate(1, dt), s["detritus"], s["service_o2"]//6)
        s["detritus"] -= rot
        s["service_o2"] -= 6*rot
        s["service_co2"] += 6*rot
        s["root_water"] += 6*rot
        s["water_reaction_delta"] += 6*rot
        for nutrient in ("n", "p"):
            refeed = s["bound_" + nutrient] * rot // max(1, detritus_before + s["standing"])
            transfer("bound_" + nutrient, "nutrients_" + nutrient, refeed)

        temp_k_scaled = s["service_heat"] // _TEMPERATURE_CAPACITY["service"]
        temp_factor = max(0, 1000 - abs(temp_k_scaled-295*SCALE)*1000//(28*SCALE))
        growth_request = min(rate(16, dt, min(q["lamp"], q["nutrients"], temp_factor)),
                             s["standing"]//10, s["service_co2"]//6, s["root_water"]//6,
                             s["nutrients_n"]*1000//35, s["nutrients_p"]*1000//8)
        if energy-used < 18*SCALE:
            growth_request = 0
        else:
            growth_request = min(growth_request, (energy-used-18*SCALE)*5)
        start_lamp = used
        growth = powered(growth_request, 200)
        lamp_draw = used-start_lamp
        s["service_co2"] -= 6*growth
        s["service_o2"] += 6*growth
        s["root_water"] -= 6*growth
        s["water_reaction_delta"] -= 6*growth
        transfer("nutrients_n", "bound_n", growth*35//1000)
        transfer("nutrients_p", "bound_p", growth*8//1000)
        standing = growth*8//100
        detritus = growth*13//100
        s["standing"] += standing
        s["detritus"] += detritus
        s["food"] += growth-standing-detritus
        transfer("standing", "detritus", min(rate(4, dt), max(0, s["standing"]-260*SCALE)))
        f.update(crop_loss=crop, decomposition=rot, photosynthesis_glucose=growth,
                 lamp_energy=lamp_draw)

        lost = 0
        for g in GAS:
            # At maximum disturbance, withdraw at most a tenth per hour.
            leak = s["habitat_" + g] * q["leak"] * dt // 600_000
            transfer("habitat_" + g, "outside_" + g, leak)
            lost += leak
        f["external_gas_transfer"] = lost

        inputs_h = rate(1400, dt) + rate(15_000, dt, q["heat_load"])
        inputs_s = rate(1500, dt) + 1800*lamp_draw + rate(40_000, dt, q["heat_load"])
        temperature_difference_k_scaled = s["habitat_heat"]//5000 - s["service_heat"]//2500
        conduct = temperature_difference_k_scaled * 300 * dt // 60
        transfer("habitat_heat", "service_heat", conduct)
        s["habitat_heat"] += inputs_h
        s["service_heat"] += inputs_s
        request_cooling = min(rate(10_000, dt, q["cooling"]),
                              max(0, s["service_heat"]-294*2500*SCALE))
        rejected = powered(request_cooling, 1, 2500)
        s["service_heat"] -= rejected
        s["heat_added"] += inputs_h+inputs_s
        s["heat_rejected"] += rejected

        remain = energy-used
        s["battery"] = min(CAPACITY, remain)
        spill = remain-s["battery"]
        s["generation"] += supply
        s["consumption"] += used
        s["spill"] += spill
        for key in ("unmet_metabolism", "unmet_water", "unmet_power"):
            s[key] += f[key]
        s["communications_age"] = 0 if q["communications"] >= 500 and served == base_demand else (
            s["communications_age"] + dt)
        f.update(generated=supply, consumed=used, spilled=spill, sensible_heat_in=inputs_h+inputs_s,
                 sensible_heat_out=rejected, comms_delivered=s["communications_age"] == 0)

        self._validate(s)
        self._state = s
        checks = residuals(s)
        signals, observed = _measurement(s, f)
        limits = [name for name in FAMILIES if signals[name] >= 100]
        symptoms = dict(
            atmosphere=dict(pressure_pa=observed["pressure_pa"],
                            oxygen_pa=observed["oxygen_pa"], carbon_dioxide_pa=observed["carbon_dioxide_pa"]),
            thermal=dict(temperature_scaled_K=observed["temperature_scaled_K"], cooling=f["sensible_heat_out"]),
            water=dict(potable=s["water"], unmet=f["unmet_water"], contaminant=s["contaminant"]),
            power=dict(battery=s["battery"], unmet=f["unmet_power"], delivered=f["consumed"]),
            ecosystem=dict(biomass=s["standing"], food=s["food"], unmet=f["unmet_metabolism"],
                           nutrients_n=s["nutrients_n"], nutrients_p=s["nutrients_p"]))
        return dict(schema=SCHEMA, tick=end_minute, minute=end_minute, dt=dt, state=dict(s),
                    flows=f, residuals=checks, signals=signals, measurements=observed, symptoms=symptoms,
                    raw_limits=limits, physical_stable=not limits, simulation_only=True,
                    execution_authority=False)
