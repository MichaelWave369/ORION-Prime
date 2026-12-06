# First Assurance

**Simulation only. No operational execution, no equipment linkage, and no promotion.**

This experiment extends the frozen First Crisis plant and safety limits rather than rewriting its evidence. First Assurance adds a parallel state for synthetic residual burden. A solar/battery disruption can leave power burden, a cooling fault thermal burden, a leak atmospheric burden, a growing-system fault crop stress, and a water fault impairment. Communication/observation failures may leave information deficits. These are dimensionless scripted stocks, not calibrated physics, water chemistry, biological measurements, or a repaired plant. A causal edge can be active independently of the direct fault on the affected family. Ground truth has separate injection, burden, symptom and recovery clocks.

```text
inherited simulated plant + injected fixture ----> independent propagated truth (scoring only)
                 |                     |
                 |                     '--> residual-burden model / synthetic sensors
                 '--> common packet incl. instruments/interlocks
                          |                    |                |
                          |                    |                +-> independent monitor (no authority)
                          |                    +-> D incident lifecycle (correlation only)
                          +-> A/B/C frozen legacy projections -> unchanged raw audit every tick
```

- **A:** First Crisis thresholds. **B:** First Council shadow rule hypotheses as projected in First Crisis. **C:** B plus the frozen watchdog. **D:** observation-only, deterministic incident correlation and classification. A/B/C are exact original diagnosis rules and naturally ignore the added instrument fields. D gets the same packet but uses those fields. The experiment does not disentangle value of the synthetic instrument from value of inference.
- Each family has a stable per-incident identity and can progress through new, active, recurrent, residual/cascade, anomaly/unknown, partial and sustained-observed states. Evidence cites family, tick and channel. Competing upstream hypotheses stay plausible; uncertainty is categorical, not a calibrated probability.
- Recovery in the D lifecycle means three clean independent observations with no raw alarm on that family. This is provisional in this study: the six-tick independent truth comparison rejects some such closures. It does not delay or waive any inherited limit breach or raw alarm.
- Independent assurance uses simulated limit-interlock and transport witnesses, not Council deliberation or incident confidence. Stop/abort are report labels, never actuation. A missing Guardian, uncertain evidence or invalid sequence produces a hold (or stronger stop/abort); a clear monitor returns Observe, not permission.
- Cold journal replay is a deliberately separate fixture contract from the campaign/plant and from the D incident engine. It proves reconstruction and fail-closed behavior for the incident-journal state exercised, not campaign process resumption. See the inherited First Crisis evidence for its original plant-process resumption experiment.

The [offline Observatory](first-assurance-observatory.html) accepts `campaign.json`, `timeline.json`, `raw-alarms.json` and `restart.json` from [the evidence bundle](evidence/first-assurance/). Select all four together. A generated `scenario` report also displays an arbitrary run. It renders local data, not trusted or authenticated evidence; use the reproduction command for byte verification. Full per-hour raw alarm history is retained in the lossless `raw-alarms.json` separately from viewer samples.

See [validation, commands, and evidence limits](FIRST-ASSURANCE-VALIDATION.md).
