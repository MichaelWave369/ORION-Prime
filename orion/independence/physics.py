"""Subminute synthetic service-buffer model coupled to the frozen minute plant.

The new electrical stock has its own exact ledger. Imports reserve energy
from the inherited battery, then post an equal export into the inherited
consumption ledger at each minute boundary. Communications is passively
degraded when this supplemental service is not delivered. Heat, atmosphere,
water, and biosphere remain inherited minute-scale simulations.
"""
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
import random

from orion.temporal import plant as inherited

SCHEMA = "orion.first-clock-independence.fast-plant.v1"
STUDY = "orion.first-clock-independence.integration-study.v1"
SCALE = inherited.SCALE
FAMILIES = inherited.FAMILIES
FAST_DEFAULTS = dict(fast_feeder=1000, fast_distribution=1000, fast_load=0)
FORCING_DEFAULTS = dict(inherited.FORCING_DEFAULTS, **FAST_DEFAULTS)
RESOLUTIONS = (1, 5, 15, 60, "edge-aware")
BUFFER_CAPACITY = 120
BASE_LOAD_PER_SECOND = 12
EXTRA_LOAD_PER_SECOND = 24
FEEDER_PER_SECOND = 16
DISTRIBUTION_PER_SECOND = 24
_MAX_SECONDS = 100_000*60
_SLOW_START_BATTERY = inherited.INITIAL_STOCK["battery"]*SCALE


def _forcing(values):
    if values is None:
        return {}
    if not isinstance(values, Mapping) or set(values) - FORCING_DEFAULTS.keys() or any(
            type(v) is not int or not 0 <= v <= 1000 for v in values.values()):
        raise ValueError("invalid synthetic electrical or minute forcing")
    return dict(values)


@dataclass(frozen=True)
class Span:
    """Apply forcing on integer seconds start+1 through stop inclusive."""
    start: int
    stop: int
    overrides: tuple

    def __post_init__(self):
        if (type(self.start) is not int or type(self.stop) is not int
                or not 0 <= self.start < self.stop <= _MAX_SECONDS):
            raise ValueError("invalid subminute forcing span")
        values = dict(self.overrides)
        if len(values) != len(self.overrides):
            raise ValueError("duplicate forcing key")
        _forcing(values)


def forcing_at(events, second):
    if type(second) is not int or not 1 <= second <= _MAX_SECONDS:
        raise ValueError("invalid forcing time")
    values = {}
    for event in events:
        if event.start < second <= event.stop:
            for name, value in event.overrides:
                default = FORCING_DEFAULTS[name]
                old = values.get(name, default)
                values[name] = min(old, value) if default else max(old, value)
    return values


def integrated_forcing(events, start, stop):
    """Average a declared input schedule over the interval, not the resulting states."""
    if (type(start) is not int or type(stop) is not int
            or not 0 <= start < stop <= _MAX_SECONDS):
        raise ValueError("invalid forcing average window")
    active = tuple(e for e in events if e.start < stop and start < e.stop)
    if not active:
        return {}
    cuts = sorted({start, stop, *(max(start, e.start) for e in active),
                   *(min(stop, e.stop) for e in active)})
    totals = dict.fromkeys(FORCING_DEFAULTS, 0)
    for a, b in zip(cuts, cuts[1:]):
        values = forcing_at(active, a+1)
        for key in totals:
            totals[key] += (b-a)*values.get(key, FORCING_DEFAULTS[key])
    return {key: value//(stop-start) for key, value in totals.items()
            if value != FORCING_DEFAULTS[key]*(stop-start)}


def seeded_events(seed, seconds):
    """Reproducible small explicit switch/buffer/overload disturbances, not sensor labels."""
    if type(seed) is not int or type(seconds) is not int or not 420 <= seconds <= _MAX_SECONDS:
        raise ValueError("invalid seeded fast fixture horizon")
    rng = random.Random(seed)
    events = [Span(62, 64, (("fast_distribution", 0),))]
    names = ("fast_distribution", "fast_feeder", "fast_load")
    bands = min(12, (seconds-120)//240)
    for i in range(bands):
        boundary = 120+i*240
        start = boundary + rng.randint(1, 45)
        size = rng.choice((1, 2, 3, 5, 9, 13, 21, 35))
        name = names[i%len(names)]
        events.append(Span(start, start+size, ((name, 1000 if name == "fast_load" else 0),)))
    return tuple(events)


def initial():
    slow = inherited.initial()
    signals, _ = inherited._measurement(slow, {})
    return dict(second=0, slow=slow, storage=BUFFER_CAPACITY, imported=0, posted=0,
                pending=0, served=0, spilled=0, demand=0,
                minute_served=0, minute_demand=0, minute_forcing={},
                last_slow_unmet=dict(unmet_metabolism=0, unmet_water=0, unmet_power=0),
                slow_signals=signals)


def _checks(s):
    checks = {"minute_" + key: value for key, value in inherited.residuals(s["slow"]).items()}
    checks.update(fast_electricity=s["storage"]-BUFFER_CAPACITY-s["imported"]+s["served"]+s["spilled"],
                  feeder_transfer=s["imported"]-s["posted"]-s["pending"],
                  coupled_electricity=(s["slow"]["battery"]-_SLOW_START_BATTERY
                                        +s["storage"]-BUFFER_CAPACITY-s["pending"]
                                        -s["slow"]["generation"]+s["slow"]["consumption"]-s["posted"]
                                        +s["slow"]["spill"]+s["served"]+s["spilled"]))
    return checks


def _validate(s):
    fields = frozenset(initial())
    if set(s) != fields or any(type(s[name]) is not int or s[name] < 0 for name in
                              fields - {"slow", "minute_forcing", "slow_signals", "last_slow_unmet"}):
        raise ValueError("invalid fast plant state shape")
    inherited.Plant(s["slow"])
    age = s["second"] % 60
    if s["second"] > _MAX_SECONDS or s["slow"]["minute"] != s["second"]//60 or (
            s["storage"] > BUFFER_CAPACITY or s["pending"] > s["slow"]["battery"]
            or s["served"] > s["demand"] or s["minute_served"] > s["minute_demand"]
            or s["minute_demand"] > s["demand"] or s["minute_served"] > s["served"]
            or s["posted"] > s["slow"]["consumption"] or s["pending"] > FEEDER_PER_SECOND*age):
        raise ValueError("invalid fast plant clocks or stock")
    if age == 0 and (s["pending"] or s["minute_demand"] or s["minute_served"] or s["minute_forcing"]):
        raise ValueError("completed minute retains pending settlement")
    if type(s["minute_forcing"]) is not dict or set(s["minute_forcing"]) - inherited.FORCING_DEFAULTS.keys() or (
            any(type(value) is not int or not -inherited.FORCING_DEFAULTS[key]*age <= value
                <= (1000-inherited.FORCING_DEFAULTS[key])*age for key, value in s["minute_forcing"].items())):
        raise ValueError("invalid minute forcing accumulation")
    if not age*BASE_LOAD_PER_SECOND <= s["minute_demand"] <= age*(BASE_LOAD_PER_SECOND+EXTRA_LOAD_PER_SECOND):
        raise ValueError("invalid partial minute demand")
    unmet = s["last_slow_unmet"]
    if type(unmet) is not dict or set(unmet) != {"unmet_metabolism", "unmet_water", "unmet_power"} or any(
            type(v) is not int or not 0 <= v <= s["slow"][k] for k, v in unmet.items()):
        raise ValueError("invalid inherited last-minute claims")
    signals, _ = inherited._measurement(s["slow"], unmet)
    if s["slow_signals"] != signals or any(_checks(s).values()):
        raise ValueError("invalid fast plant evidence or conservation")


class FastPlant:
    def __init__(self, state=None):
        self._state = initial() if state is None else deepcopy(state)
        _validate(self._state)
        _, self._measurements = inherited._measurement(self._state["slow"], self._state["last_slow_unmet"])

    @property
    def state(self):
        return deepcopy(self._state)

    def _second_interval(self, end, force, dt):
        s = self._state
        # Idle supply can recharge physical buffer; feeder draws no energy that
        # has not been reserved from the actual inherited battery stock.
        wanted = BASE_LOAD_PER_SECOND*dt+EXTRA_LOAD_PER_SECOND*dt*force.get("fast_load", 0)//1000
        feeder = FEEDER_PER_SECOND*dt*min(force.get("fast_feeder", 1000), force.get("power_bus", 1000))//1000
        received = min(feeder, s["slow"]["battery"]-s["pending"],
                       BUFFER_CAPACITY-s["storage"]+wanted)
        available = s["storage"]+received
        distribution = DISTRIBUTION_PER_SECOND*dt*force.get("fast_distribution", 1000)//1000
        served = min(available, wanted, distribution)
        remain = available-served
        s["storage"] = min(remain, BUFFER_CAPACITY)
        spill = remain-s["storage"]
        s["imported"] += received
        s["pending"] += received
        s["served"] += served
        s["spilled"] += spill
        s["demand"] += wanted
        s["minute_demand"] += wanted
        s["minute_served"] += served
        s["second"] = end
        deltas = s["minute_forcing"]
        for key in force.keys() & inherited.FORCING_DEFAULTS.keys():
            deltas[key] = deltas.get(key, 0)+(force[key]-inherited.FORCING_DEFAULTS[key])*dt
        if end % 60 == 0:
            # Post equal-and-opposite battery and consumption entries as the
            # separate feeder transfer. Battery state never goes below zero.
            slow = dict(s["slow"])
            slow["battery"] -= s["pending"]
            slow["consumption"] += s["pending"]
            s["posted"] += s["pending"]
            s["pending"] = 0
            minute_forcing = {key: base+deltas.get(key, 0)//60
                              for key, base in inherited.FORCING_DEFAULTS.items()}
            delivered_ratio = s["minute_served"]*1000//s["minute_demand"]
            minute_forcing["communications"] = min(minute_forcing["communications"], delivered_ratio)
            update = inherited.Plant(slow).step(end//60, minute_forcing)
            s["slow"] = update["state"]
            s["slow_signals"] = update["signals"]
            s["last_slow_unmet"] = {key: update["flows"][key] for key in s["last_slow_unmet"]}
            self._measurements = update["measurements"]
            s["minute_demand"] = s["minute_served"] = 0
            deltas.clear()
        return dict(demand=wanted, served=served, unmet=wanted-served, received=received, spilled=spill)

    def step(self, end_second, forcing=None, dt=1):
        if (type(dt) is not int or not 1 <= dt <= 60 or type(end_second) is not int
                or end_second != self._state["second"]+dt or end_second > _MAX_SECONDS):
            raise ValueError("invalid subminute clock or interval")
        force = _forcing(forcing)
        intervals = []
        while self._state["second"] < end_second:
            second = self._state["second"]
            n = min(end_second-second, 60-second%60)
            intervals.append(self._second_interval(second+n, force, n))
        flows = {key: sum(row[key] for row in intervals) for key in intervals[0]}
        checks = _checks(self._state)
        if any(checks.values()):
            raise AssertionError("conservation failure")
        signals = dict(self._state["slow_signals"])
        if flows["unmet"]:
            signals["power"] = max(signals["power"], 100+100*flows["unmet"]//flows["demand"])
        limits = [key for key in FAMILIES if signals[key] >= 100]
        measurements = deepcopy(self._measurements)
        measurements.update(fast_buffer_scaled_kwh=self._state["storage"],
                            fast_service_demand_scaled_kwh=flows["demand"],
                            fast_service_delivered_scaled_kwh=flows["served"],
                            fast_service_unmet_scaled_kwh=flows["unmet"])
        return dict(schema=SCHEMA, tick=end_second, second=end_second, dt=dt,
                    legacy_minute=self._state["slow"]["minute"], state=self.state,
                    flows=flows, fast_unmet=flows["unmet"], fast_hazard=bool(flows["unmet"]),
                    measurements=measurements, residuals=checks, signals=signals, raw_limits=limits,
                    physical_stable=not limits, simulation_only=True, execution_authority=False)


def integrate(seconds, events=(), *, resolution=1):
    if (type(seconds) is not int or not 1 <= seconds <= _MAX_SECONDS
            or type(resolution) not in (str, int) or resolution not in RESOLUTIONS):
        raise ValueError("invalid study time or resolution")
    events = tuple(events)
    edges = sorted({time for e in events for time in (e.start, e.stop) if 0 < time < seconds})
    p, t, steps, peak, hazard_seconds = FastPlant(), 0, 0, 0, 0
    pending_hazard = False
    hazard_episodes = 0
    worst = {}
    edge_index = 0
    while t < seconds:
        # Both coarse and reference arms integrate prescribed forcing; only
        # the offline edge-aware solver uses its known numerical discontinuities.
        n = min(60 if resolution == "edge-aware" else resolution, 60-t%60, seconds-t)
        if resolution == "edge-aware":
            while edge_index < len(edges) and edges[edge_index] <= t:
                edge_index += 1
            if edge_index < len(edges):
                n = min(n, edges[edge_index]-t)
        out = p.step(t+n, integrated_forcing(events, t, t+n), dt=n)
        if out["fast_hazard"] and not pending_hazard:
            hazard_episodes += 1
        pending_hazard = out["fast_hazard"]
        hazard_seconds += n*int(pending_hazard)
        peak = max(peak, out["signals"]["power"])
        for key, value in out["residuals"].items():
            worst[key] = max(worst.get(key, 0), abs(value))
        t += n
        steps += 1
    ss = out["state"]
    return dict(resolution=resolution, seconds=seconds, steps=steps, fast_hazard_episodes=hazard_episodes,
                fast_hazard_seconds_endpoint_weighted=hazard_seconds, power_signal_peak=peak,
                fast_unmet=ss["demand"]-ss["served"], fast_buffer=ss["storage"], exact_residuals=worst,
                total_feeder_transfer=ss["imported"], legacy_minute=ss["slow"]["minute"],
                inherited_end_stock={key: ss["slow"][key] for key in
                                     ("battery", "water", "food", "habitat_heat", "service_heat")})


def convergence(seconds=2*3600, seed=369):
    events = seeded_events(seed, seconds)
    results = [integrate(seconds, events, resolution=r) for r in RESOLUTIONS]
    reference = results[0]
    comparisons = [dict(resolution=r["resolution"],
                        absolute_unmet_delta=abs(r["fast_unmet"]-reference["fast_unmet"]),
                        hazard_episode_delta=r["fast_hazard_episodes"]-reference["fast_hazard_episodes"],
                        slow_end_stock_delta={k: r["inherited_end_stock"][k]-reference["inherited_end_stock"][k]
                                              for k in reference["inherited_end_stock"]})
                   for r in results[1:]]
    return dict(schema=STUDY, seed=seed, seconds=seconds,
                spans=[dict(start=e.start, stop=e.stop, forcing=dict(e.overrides)) for e in events],
                results=results, comparisons=comparisons, stock_scale=SCALE,
                reference="one_second_synthetic_integration_not_physical_calibration",
                edge_aware_basis="known prescribed forcing changes and inherited minute boundaries",
                unchanged_slow_resolution="60 seconds; not evidence of subminute thermal dynamics",
                simulation_only=True, execution_authority=False)
