# Model card | ORION Ecologist 0.1.0

**Status: NOT_PROMOTED. Research only. Authority: none.**

| Candidate | Implementation | Selection result |
|---|---|---|
| Persistence | Keep observed levels and status; repeat trailing harvest rate | Independent non-learned baseline |
| Nominal physics | Roll current synthetic state forward with the existing Garden equations and no scheduled faults | Best comparator; privileged current state |
| Ridge | Four horizon-specific, regularized multivariate autoregressors over causal telemetry and lags | Best learned validation candidate |
| Boosted | Up to 36 shallow multi-output residual stumps per horizon, fixed shrinkage | Retained; worse than ridge |
| Ensemble | Equal mean of ridge and boosted predictions; mission-residual intervals | Retained; worse than ridge |

Ridge and stump heads are fitted, not hand-written prediction coefficients.
They share 47 input features and predict 11 targets at each horizon. Losses
normalize targets by fixed engineering scales so larger units do not dominate.
Output clamps express the simulator's target representation, not validated
physical laws. Boosting follows the additive fitted-residual principle of
[Friedman's gradient boosting paper](https://doi.org/10.1214/aos/1013203451);
this is not a third-party boost library.

**Architecture directions not trained:** Recurrent state could improve handling
of temporal sequences and missingness, while a
[temporal convolution](https://arxiv.org/abs/1803.01271) offers fixed causal
receptive fields. Compact [multi-horizon attention](https://arxiv.org/abs/1912.09363)
would need substantially more independent missions and evaluation families.
A physics-informed residual learner could score a hidden-fault correction to
nominal roll-forward; it needs a telemetry-equivalent physics comparator and
separate new holdout, not the already inspected test set. These research
options were assessed as next experiments, not benchmarked implementations.
The current learned ensemble's empirical intervals are not Bayesian nor
formal confidence bounds.

## Abstention and limits

Bounds expand observed training-feature extrema by 20% of each feature's span
plus a tiny numerical tolerance. This does not detect all joint-distribution
shifts. A model also abstains when calibration radius is too wide, telemetry is
missing, or promotion gates failed (unless the explicit research probe is used).
Empirical per-output intervals use the 90th percentile of mission-max absolute
residuals on **three** calibration missions, effectively a maximum here; they
have no exchangeability or formal coverage guarantee on unseen families.
Point-error comparisons are performed on matched complete-window observations,
including extrapolations; selective errors and model abstentions are reported
separately. The evidence includes false alarms, missed warnings and worst
predictions, not just an aggregate score.

Do not put this model between sensors and real controls, use it as a safety
interlock, estimate physiological risk from it, or use it in an occupied
habitat. No hardware, grants, credentials, weight edits during inference,
self-training or emergency fallback authority. The raw Rust scorer has no
advisory contract and must not be substituted for the Python wrapper.
