"""Convergence fixtures for separate physical integrations at multiple time steps."""
from dataclasses import dataclass
from .plant import FAMILIES, FORCING_DEFAULTS, Plant, SCALE, TIMESTEPS, _forcing

SCHEMA = "orion.first-temporal-corroboration.integration-convergence.v1"
RESOLUTIONS = TIMESTEPS + ("adaptive",)


@dataclass(frozen=True)
class Span:
    """Forcing applies on the integer minutes start+1 through stop inclusive."""
    start: int
    stop: int
    overrides: tuple

    def __post_init__(self):
        if (type(self.start) is not int or type(self.stop) is not int
                or not 0 <= self.start < self.stop <= 100_000):
            raise ValueError("invalid forcing span")
        rows = dict(self.overrides)
        if len(rows) != len(self.overrides):
            raise ValueError("duplicate forcing name")
        _forcing(rows)


PULSE_FIXTURE = (
    Span(63, 65, (("power_bus", 0),)),
    Span(224, 296, (("heat_load", 1000), ("cooling", 0))),
    Span(355, 462, (("leak", 1000), ("water_contamination", 850))),
    Span(770, 970, (("solar", 0), ("crop_damage", 600), ("water_recovery", 150))),
)


def forcing_at(events, minute):
    if type(minute) is not int or not 1 <= minute <= 100_000:
        raise ValueError("invalid forcing query minute")
    flags = {}
    for event in events:
        if event.start < minute <= event.stop:
            for key, factor in event.overrides:
                original = flags.get(key, FORCING_DEFAULTS[key])
                flags[key] = min(original, factor) if FORCING_DEFAULTS[key] else max(original, factor)
    return flags


def integrated_forcing(events, start, stop):
    """Average forcing over known fixture-time input; equality of exposure is not equality of trajectories."""
    if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= 100_000:
        raise ValueError("invalid forcing integration interval")
    events = tuple(e for e in events if e.start < stop and start < e.stop)
    if not events:
        return {}
    cuts = sorted({start, stop, *(max(start, e.start) for e in events),
                   *(min(stop, e.stop) for e in events)})
    totals = dict.fromkeys(FORCING_DEFAULTS, 0)
    for a, b in zip(cuts, cuts[1:]):
        at = forcing_at(events, a+1)
        for key in totals:
            totals[key] += (b-a)*at.get(key, FORCING_DEFAULTS[key])
    return {key: total//(stop-start) for key, total in totals.items()
            if total != FORCING_DEFAULTS[key]*(stop-start)}


def _adaptive(prior):
    # Causal state-only stride selection. Known synthetic forcing is integrated
    # inside the chosen interval, but no future disturbance chooses the stride.
    if prior is None or max(prior.values()) >= 85:
        return 1
    return 5 if max(prior.values()) >= 60 else 15


def integrate(minutes, events=(), *, resolution=1):
    if type(minutes) is not int or not 1 <= minutes <= 100_000 or resolution not in RESOLUTIONS or (
            type(resolution) not in (int, str)):
        raise ValueError("invalid independent integration")
    events = tuple(events)
    model, last, start, steps = Plant(), None, 0, 0
    hazard_signal_peaks = dict.fromkeys(FAMILIES, 0)
    hazard_minutes_endpoint_weighted = dict.fromkeys(FAMILIES, 0)
    absolute_residual_max = {}
    step_sizes = {}
    while start < minutes:
        proposed = _adaptive(last["signals"] if last else None) if resolution == "adaptive" else resolution
        # Keep exact hour-alignment checkpoints for honest cross-resolution comparison.
        dt = min(proposed, minutes-start, 60-(start % 60))
        stop = start+dt
        last = model.step(stop, integrated_forcing(events, start, stop), dt=dt)
        for family, signal in last["signals"].items():
            hazard_signal_peaks[family] = max(hazard_signal_peaks[family], signal)
            hazard_minutes_endpoint_weighted[family] += dt*int(signal >= 100)
        for key, residual in last["residuals"].items():
            absolute_residual_max[key] = max(absolute_residual_max.get(key, 0), abs(residual))
        start = stop
        steps += 1
        step_sizes[str(dt)] = step_sizes.get(str(dt), 0)+1
    return dict(resolution=resolution, minutes=minutes, steps=steps, step_sizes=step_sizes,
                hazard_signal_peaks=hazard_signal_peaks,
                hazard_minutes_endpoint_weighted=hazard_minutes_endpoint_weighted,
                absolute_residual_max=absolute_residual_max, end_state=last["state"],
                end_measurements=last["measurements"])


def convergence(minutes=72*60, events=PULSE_FIXTURE):
    runs = [integrate(minutes, events, resolution=r) for r in RESOLUTIONS]
    reference = runs[0]
    keys = ("water", "food", "battery", "standing", "habitat_heat", "service_heat",
            "habitat_o2", "service_o2")
    comparisons = [
        dict(resolution=run["resolution"],
             absolute_end_stock_error={key: abs(run["end_state"][key]-reference["end_state"][key])
                                       for key in keys},
             peak_signal_error={family: abs(run["hazard_signal_peaks"][family]
                                            - reference["hazard_signal_peaks"][family])
                                for family in FAMILIES},
             first_minute_model_hazard_absent_at_resolution=[
                 family for family in FAMILIES if reference["hazard_signal_peaks"][family] >= 100
                 and run["hazard_signal_peaks"][family] < 100])
        for run in runs[1:]]
    return dict(schema=SCHEMA, minutes=minutes, runs=runs, comparisons=comparisons,
                stock_scale=SCALE, reference="separate_1_minute_integration_not_physical_truth",
                hazard_duration_basis="endpoint_weighted_at_each_independent_integration_not_interpolated",
                forcing_basis="fixture time-weighted average with integer round-down",
                adaptive_basis="1 minute near prior >=85, 5 minutes >=60, else 15; no lookahead for stride",
                simulation_only=True, execution_authority=False)
