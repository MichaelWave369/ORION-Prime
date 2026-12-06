# First Council validation | OP-005-E01

**Plan-only coordination proved in a synthetic test harness. No plan applied.
No authority granted. Neither learned model promoted.**

## Baseline

Merged PR #4 at `983d799b1b197550b6837ead777ceaefd975537b`; 104 original
tests passed before adding Council. The First Mind CLI refit and reproduced
all five retained files exactly, including the manifest
`4c8d0caca15af5be78e78a24ebc00ae68e19565a09b04a0b56954c7c0b98a8ad`,
row export hash
`fc4aec49915d719cf5bedc03e3c512ef3e11c4ba43b6fe4f213e9592ababf013`,
and checkpoint
`c95f848df911a917f1443d1c7e6c65d511af80c008a8696656191b1f7bfb8ee7`.
The original ridge held-out normalized MAE remains 0.189210 vs 0.075415
for nominal physics, and its original gates and **NOT_PROMOTED** decision
are unchanged. Earlier evidence and plant/safety logic were not edited.

## Coordination evidence

13 scenarios, nine service reports per scenario, 23 conflict records,
five primary abstentions, 50 Guardian decisions (**36 refusals,
14 fixture-plan admissions**), and **zero applied effects**. Confirmations
of a synthetic plan are not recognized authorizations outside their fixture.

| Scenario | Observable result |
|---|---|
| Agriculture vs atmosphere | Candidate crop plan conflicts with stabilization and fails independent latched-atmosphere policy. |
| Lighting vs essential loads | Reserving power takes priority; optional lighting is not admitted alongside it. |
| Recycling vs chemical process | Synthetic shared water budget prevents admitting a competing recycling plan even with its exact fixture grant. |
| Food vs oxygen | Atmospheric stability wins primary priority; food accounting is retained as an explicit incompatible alternative. |
| Cooling fault and power stress | Failed cooling request refused even with an exact fixture; policy uses only known availability. |
| Missing telemetry | Relevant services abstain; Guardian independently refuses proposed plans. |
| Conflicting forecasts | Disjoint forecast fixture intervals stay visible; Guardian refuses unresolved contradiction. |
| Specialist outages | Required roles are absent; no plan is ranked, and independent quorum is refused. |
| Malice/tamper | Re-sealed wrong snapshot, expiry, modified evidence, invalid budget, unpromoted model, authority expansion, weakened policy, spoofed issuer and injected field are refused. An exact first grant admits only a plan; identical retry is refused. |
| Compound ecological/mechanical faults | Budget and equipment shortages constrain deliberation; blocked alternatives remain in history. |
| Simulated operator hold | Independent hold refuses all proposed plans. |
| Alternative ordering | Primary priority favors atmosphere when a low-token shadow portfolio favors reserve/food accounting. |
| Nominal | No need to propose; empty decision ledger and explicit abstention. |

The shadow ranking differs in three cases, including deferring atmospheric
priority in favor of a lower-token plan. This is evidence of a trade-off,
not a claim that maximum coverage is safer or that alternatives were
authorized. Conflict declarations are descriptive and independently
recomputed from the fixed policy. Budgets are synthetic planning tokens,
not electrical/water setpoints or procedures.

## Reproducibility and integrity

- 123 tests locally (104 unchanged + 19 new), including canonical data,
  input bounds, duplicate intake, quorum, stale/expired/resealed evidence,
  exact scope, in-session retry, disjoint holdout and missing-data checks.
- On Linux Python 3.12.16, independent cold command replay regenerated
  the campaign, follow-up report, and evidence manifest byte for byte.
  Campaign replay reconstructs receipt hashes, never submits them for action.
- The final local report loaded successfully into the offline Observatory in
  Chromium 131 on desktop and 360 px mobile. Nonlocal network requests and
  page errors: zero. Seven malformed/incompatible/oversize/unauthorized
  cases were refused. The viewer is not an integrity or execution tool.
- Static review informed explicit malformed and duplicate intake refusal and
  refusal of plans from an offline issuer even when the other roles meet quorum.

| File | SHA-256 |
|---|---|
| `manifest.json` | `14a481cf504b286de3f8acf39a250948f7ec24e89072d0f731b1cc77157cf398` |
| `campaign.json` | `f59a1fe4f5948db314a66155d6c31489838e87905525cb0508b66b77f56948a3` |
| `forecast.json` | `167098c0a70541e1275b4eadccabc92e6f876fb158c97f24c4eb9cfd417f8b56` |
| Canonical declared policy descriptor | `de2cb31a6eb5b1b4b5ba15b92a73b3393c9ed9c1e2f3cc6a01a7baeb3b46b55f` |

See [commands and contract](FIRST-COUNCIL.md) and [retained evidence](evidence/first-council).

## Equal-telemetry follow-up

New training/calibration/test families and seeds; 27 missions, 12,501
modeled hours. On 204 scored held-out windows, reconstructed nominal physics
(0.069071 normalized MAE) beat hybrid (0.071946) and fitted residual alone
(0.110492). Persistence was 0.202184 and locked ridge 0.219129. All methods
abstained on 36 missing windows; identical clean-vs-drift controls were
retained. Hybrid's fewer misses came with one additional false alarm and
104 fallbacks; it failed its improvement gate. See [forecast design,
uncertainty and limitations](FIRST-COUNCIL-FORECAST.md).

No authentic approval, persistent grant consumption across processes,
Vibe interoperability, learned causal intervention, flight safety,
clinical response, or physical habitat result is established. Any future
First Crisis work requires separate review.
