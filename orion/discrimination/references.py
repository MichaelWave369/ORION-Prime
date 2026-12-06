"""Synthetic numeric reference instruments; no equipment access or control."""
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from math import isfinite
import re

SCHEMA = "orion.first-discrimination.reference.v1"
UNITS = "normalized_deviation"
CHANNELS = ("thermal", "energy_flow", "mass_balance", "reserve_estimate",
            "equipment_response", "remote_spatial", "independent_time",
            "alternate_principle", "channel_health")
_FAULTS = {"independent", "shared", "drift", "missing", "delay",
           "correlated", "spoof", "provenance", "irreducible"}
_FAMILY = re.compile(r"[a-z][a-z0-9_]{0,63}")


@dataclass(frozen=True)
class Instrument:
    offset: tuple
    uncertainty: float
    principle: str
    domain: str
    equation: str
    cost: int
    latency: int


INSTRUMENTS = {
    "thermal": Instrument(("temperature",), .04, "local_temperature_proxy",
                          "main", "temperature", 2, 0),
    "energy_flow": Instrument(("inflow", "outflow"), .06, "signed_energy_closure",
                              "main", "inflow - outflow", 2, 0),
    "mass_balance": Instrument(("mass_in", "mass_out"), .07, "signed_material_closure",
                                "mass", "mass_in - mass_out", 3, 1),
    "reserve_estimate": Instrument(("reserve",), .11, "bounded_inventory_estimator",
                                    "main", "reserve", 4, 1),
    "equipment_response": Instrument(("response",), .05, "passive_response_proxy",
                                       "main", "response", 3, 0),
    "remote_spatial": Instrument(("remote",), .09, "spatial_redundancy",
                                  "remote", "remote", 5, 2),
    "independent_time": Instrument(("time_skew",), .02, "clock_residual",
                                    "clock", "time_skew", 1, 0),
    "alternate_principle": Instrument(("alternate",), .08, "alternate_synthetic_transducer",
                                        "alternate", "alternate", 6, 2),
    "channel_health": Instrument(("health",), .03, "local_channel_diagnostics",
                                  "diagnostics", "health", 1, 0),
}
PHYSICAL_FIELDS = frozenset(field for i in INSTRUMENTS.values() for field in i.offset)
_DEFAULT_TARGET = {
    "independent": "thermal", "drift": "thermal", "missing": "thermal",
    "delay": "thermal", "provenance": "alternate_principle",
}


def _sample_value(physical, fields):
    entries = [physical.get(key) for key in fields]
    if any(value is None for value in entries):
        return None
    first, *remaining = entries
    return float(first) - (float(remaining[0]) if remaining else 0.0)


def _fault_selection(faults):
    if isinstance(faults, (str, bytes, Mapping)):
        raise ValueError("faults must be a sequence of synthetic fixture tokens")
    chosen = set()
    for value in faults:
        if type(value) is not str:
            raise ValueError("invalid synthetic instrument fault")
        name, sep, target = value.partition(":")
        if name not in _FAULTS or (sep and (name not in _DEFAULT_TARGET or target not in CHANNELS)):
            raise ValueError("unknown synthetic instrument fault or channel")
        chosen.add((name, target if sep else _DEFAULT_TARGET.get(name)))
    return chosen


def sample(*, tick, family, physical, faults=(), prior=None):
    """Create an observed-only frame; signed deviations have synthetic units.

    Input physical fields are simulated quantities, not injection labels. Missing
    inputs produce no observation. Potentials are deliberately local residuals,
    not calibrated physical measurements. Fault flags modify the instrument model
    and are never emitted. An irreducible fixture can make physically distinct
    worlds emit identical complete observed frames, including claimed provenance.
    """
    if type(tick) is not int or not 1 <= tick <= 10**9:
        raise ValueError("invalid instrument tick")
    if type(family) is not str or not _FAMILY.fullmatch(family):
        raise ValueError("invalid instrument family")
    if not isinstance(physical, Mapping) or set(physical) - PHYSICAL_FIELDS:
        raise ValueError("unexpected normalized physical fields")
    for n in physical.values():
        if n is None:
            continue
        if type(n) not in (int, float) or not -10**6 <= n <= 10**6 or not isfinite(n):
            raise ValueError("normalized physical input outside finite fixture bounds")
    selected = _fault_selection(faults)
    if prior is not None and not isinstance(prior, Mapping):
        raise ValueError("invalid prior observation frame")
    result = {}
    for name, instrument in INSTRUMENTS.items():
        source = f"{family}.{name}.fixture_sensor"
        dependencies = [f"{family}.{instrument.domain}.{d}" for d in ("clock", "power", "transport", "calibration")]
        value = _sample_value(physical, instrument.offset)
        observed_tick = tick if value is not None else None
        status = "available" if value is not None else "missing"
        # Uncertainty is a declared nominal interval half-width, not a
        # guarantee or confidence probability under simulated instrument defects.
        uncertainty = instrument.uncertainty
        provenance = "fixture_declared"
        if value is not None:
            if ("independent", name) in selected:
                value += .85
            if ("drift", name) in selected:
                value += .03 * min(30, tick)
            if ("shared", None) in selected and instrument.domain == "main":
                value += .7
            if ("correlated", None) in selected and instrument.domain == "main":
                value = .05
                dependencies.append(f"{family}.common_derived.gateway")
            if ("spoof", None) in selected and instrument.domain == "main":
                value = 0.0
            if ("irreducible", None) in selected:
                value = 0.0
        if ("provenance", name) in selected:
            source = f"{family}.{name}.unbound_origin"
            provenance = "unbound_origin"
            if value is not None:
                status = "unbound"
        if ("delay", name) in selected:
            older = prior.get(name) if prior else None
            if older is not None and not isinstance(older, Mapping):
                raise ValueError("invalid delayed observation row")
            if older is None or older.get("value") is None:
                value, observed_tick, status = None, None, "missing"
            else:
                if not isinstance(older, Mapping) or older.get("schema") != SCHEMA or older.get("channel") != name:
                    raise ValueError("delay requires a prior observation from the same channel")
                at = older.get("observed_tick")
                if type(at) is not int or not 1 <= at < tick:
                    raise ValueError("delay requires a prior observation tick")
                keys = ("schema", "channel", "value", "uncertainty", "observed_tick", "unit",
                        "equation", "principle", "calibration", "sources", "dependencies",
                        "trust", "cost", "latency")
                if any(key not in older for key in keys):
                    raise ValueError("incomplete delayed observation")
                result[name] = {key: deepcopy(older[key]) for key in keys}
                result[name].update(status="stale", quality="stale", age=tick - at,
                                    simulation_only=True, execution_authority=False)
                if ("missing", name) not in selected:
                    continue
        if ("missing", name) in selected:
            value, observed_tick, status = None, None, "missing"
        quality = (provenance if value is not None and provenance != "fixture_declared"
                   else "nominal" if status == "available" else status)
        result[name] = dict(schema=SCHEMA, channel=name, value=None if value is None else round(value, 8),
                            uncertainty=uncertainty, observed_tick=observed_tick,
                            age=tick - observed_tick if observed_tick is not None else None,
                            unit=UNITS, equation=instrument.equation, principle=instrument.principle,
                            calibration=f"{name}.synthetic.nominal_interval.v1",
                            sources=[source], dependencies=dependencies,
                            trust=provenance, status=status, quality=quality,
                            cost=instrument.cost, latency=instrument.latency,
                            simulation_only=True, execution_authority=False)
    return result
