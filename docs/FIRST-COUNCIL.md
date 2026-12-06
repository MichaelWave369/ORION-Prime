# Operation First Council | OP-005 v0.1

**Research simulation only. Zero execution authority.** Nine bounded services
deliberate over a shared snapshot. Some propose a synthetic planning option;
others report observations or abstain. Ranking one option above another never
changes the simulated plant, and it never authorizes execution.

## Run offline

Python 3.12+ standard library. From the repository root:

```sh
python -m orion.council scenario agriculture_vs_air
python -m orion.council scenario tampered_proposals
python -m orion.council campaign --output first-council-local.json
python -m orion.council export --output-dir first-council-regenerated
python -m orion.council reproduce --bundle docs/evidence/first-council --manifest-sha256 14a481cf504b286de3f8acf39a250948f7ec24e89072d0f731b1cc77157cf398
```

Use a new output filename/directory; export refuses to overwrite. Open the
[Council Observatory](first-council-observatory.html) locally and select the
[retained campaign](evidence/first-council/campaign.json) or your regenerated
campaign. The viewer has no network, application, approval, or trust role.
Use `reproduce` with the expected manifest SHA obtained from a separately
trusted source to verify content, not the viewer's rendering.

## Where the boundaries are

1. **Plant and fixture:** Replay First Garden to the declared tick using its
   existing deterministic proposal and admission path. Extract observations,
   then apply explicitly documented synthetic observation/availability
   overrides to challenge deliberation. Keep separate digests of the
   unmodified plant state and the fixture description. Fixture overrides are
   not new physics, hardware fault models, or measurements.
2. **Snapshot:** Versioned canonical JSON bytes, parse/validate once into a
   frozen value. Callers get defensive copies. Provenance is replay-bound,
   not signed. Missing readings are null, not zero. Contradictory forecast
   envelopes are retained, not averaged away.
3. **Services:** Independently scoped observations and proposal allowlist.
   The coordinator has no proposal issuer or grant privileges. ORION Guardian
   the service reports constraints; the separate Guardian evaluator checks
   them, irrespective of the service's advice.
4. **Ranking:** Central priority ranking sorts by policy rank then identifier
   and applies resource/conflict constraints. A shadow strategy maximizes
   the count of feasible plans, then minimizes dimensionless resource use
   and breaks ties by priority. Both require at least five available reports
   including LifeSupport and Guardian. Neither produces grants. Unanimity
   has no special authority.
5. **Guardian:** Checks independently from ranking: snapshot/tick, expiry,
   nonce, issuer/availability, evidence, claimed basis, fixed policy,
   known equipment, synthetic limits, budget and conflict state. The
   isolated experiment harness supplies a simulated operator fixture bound
   to exact snapshot, intent, session tick and scope. There is no route in
   the CLI to submit arbitrary external grants or execute an admitted plan.
6. **Receipts:** Policy outcome, selected plans, declined alternatives and
   exact fixture-grant witnesses are separate from observed effects (none).
   The harness burns nonces for admitted plans in one campaign session.
   Cold reconstruction creates no persistent permission, real operator
   identity, or effect. A new process's clean session is not a durable
   one-use authorization service.

| Service | Current bounded function |
|---|---|
| Navigator | Explicit abstention: no trajectory or guidance simulator in First Garden. |
| LifeSupport | Observes atmosphere/water, proposes synthetic stabilization or recycling priority. |
| Ecologist | Reports the existing deterministic one-hour Garden envelope; proposes simulated crop priority. **No unpromoted ridge use.** |
| Engineer | Reports cooling/lamp availability, proposes marking a failed item unavailable in the plan. |
| Energy | Reports temperature deviation and token budget, proposes reserving power or cooling priority. |
| Medic | Reports synthetic environmental exposure indicators or abstains when unavailable. No medical advice or crew diagnosis. |
| Quartermaster | Observes synthetic accessible reserves and time buffer, proposes accounting priority. |
| Guardian | Reports policy/hold state. Cannot self-admit, rank, or execute. |
| Scientist | Reports telemetry/forecast anomalies and provenance limits; no causality claim. |

No service is represented as a trained model. The separate
[forecasting follow-up](FIRST-COUNCIL-FORECAST.md) trains a residual and tests a
hybrid on new synthetic data. Neither is deployed in the council.

## Local wire schemas

The exact v1 validator and intent factory are in
[`orion/council/contracts.py`](../orion/council/contracts.py). Canonical
wire format for this implementation is ASCII-safe JSON, lexicographic object
keys, compact separators and a final LF before SHA-256. No cross-language
floating-point canonicalization or signatures are implied.

| Schema | Required binding |
|---|---|
| `orion.council.snapshot.v1` | Mission, tick, mode and fixed synthetic domain; observations, inventories, ecosystem, equipment, bounded forecasts, missing and contradictory paths; policy descriptor digest, fixture hold flag and reviewer availability; source revision and plant/fixture digests. |
| `orion.council.intent.v1` | Issuer, mission, exact snapshot SHA-256, tick and inclusive same-tick expiration; derived nonce; exact evidence paths/values/object hashes, evidence grade, deterministic model basis, bounded action identifier, qualitative consequence and uncertainty, fixed token costs, conflict list, policy name/digest and plan-only class. |
| `orion.council.fixture-grant.v1` | Exact proposal digest, snapshot digest, mission, tick, policy descriptor digest, one-use declaration, rehearsal fixture origin and plan-only scope. **Not human credentials or an executable permit.** |
| `orion.council.decision-receipt.v1` | Snapshot, proposal and grant digests and complete fixture witnesses; policy descriptor digest, refusal/admission reason, sequential index, previous and current record SHA-256. No effect field can assert applied action. |
| `orion.first-council-evidence.v1` | Exact lengths and SHA-256 of both reports, thirteen scenario heads, parent model-manifest pin and no authority. Not a signature. |

A policy descriptor SHA fingerprints declared rules/limits, not compiled
code, runtime integrity, or physical safety. Reproduce against the pinned
implementation. A malicious party could rehash a standalone envelope;
trusted pins and exact reconstruction are what detect substitution here.

## Vibe compatibility boundary

Reviewed public Vibe at `9bcfa4cb7d89ba584dfca25276c4f5c72c1c9dd7`:
[intent/proof projections](https://github.com/MichaelWave369/Vibe/blob/9bcfa4cb7d89ba584dfca25276c4f5c72c1c9dd7/vibe/interchange.py#L109-L194),
[negotiated conflicts](https://github.com/MichaelWave369/Vibe/blob/9bcfa4cb7d89ba584dfca25276c4f5c72c1c9dd7/vibe/negotiation.py#L146-L185),
and [separate verification and policy results](https://github.com/MichaelWave369/Vibe/blob/9bcfa4cb7d89ba584dfca25276c4f5c72c1c9dd7/vibe/merge_verify.py#L949-L987).
Vibe's Stage 06 `.vibepack` rehearsal separately established custody and
historical-approval distinctions; the public source tree does not expose
that envelope or receipt verifier as a runtime API. ORION implements a
**Vibe-inspired local compatibility contract**, not a verified Vibe parser,
interchange implementation, signature verifier or authorization adapter.
A Stage 05/06 package or historical approval is never an ORION grant. No
external repository is changed.
