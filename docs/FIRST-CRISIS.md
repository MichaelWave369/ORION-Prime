# Operation First Crisis | OP-006 v0.1

**Strictly simulation only, no execution authority.** First Crisis adds seeded
failure injection, shared observations, bounded diagnosis and watchdog
monitoring, atomic checkpoint experiments and transparent comparative evidence
on the unchanged First Council baseline. It does not implement a spacecraft,
clinical system, plant interface, or operational authorization service.

## Run offline

Python 3.12+ standard library. From the repository root:

```sh
python -m orion.crisis scenario heldout_water_exec --hours 72 --full-trace --output water-trace.json
python -m orion.crisis campaign --output crisis-full.json
python -m orion.crisis export --output-dir crisis-regenerated
python -m orion.crisis reproduce --bundle docs/evidence/first-crisis --manifest-sha256 e67d589d87c7bb34e05699d40d5d58ed551af13c75f98792d7d73210a5c4c611
python -m orion.crisis restart-demo
python -m orion.crisis.checkpoint demonstrate
```

Outputs require fresh names. Open the [offline Observatory](first-crisis-observatory.html)
and select the retained [campaign index](evidence/first-crisis/campaign.json)
for previews, a numbered timeline shard for complete sampled timelines, or
your generated full campaign file. Every change-of-state sample, periodic
sample, preview refusal and restart-request marker is reproducible. Use
`scenario --full-trace` for tick-by-tick truth, common telemetry, diagnosis,
watchdog and preview decisions. The Observatory cannot control anything and
does not verify the report. Use the pinned replay command for verification.

## Layers and authority

- **Truth**: Seeded fault windows and state-dependent dependency rules in the
  synthetic simulator. Physical inventory math composes the existing Garden
  biology and Breath transfer/assessment primitives. First Crisis configures
  bounded synthetic derating, quarantine (transfer to reject inventory, no
  organism or pathogen model), finite resource failures and available inputs.
  A no-fault regression compares the exact plant objects against First Garden.
- **Observation**: A common packet has a sample tick, limited environmental
  channels and transport status. Some readings are null, held stale, biased,
  or contradicted by a redundant channel. Packet IDs expose repeated delivery
  without reapplying the plant tick. Fault IDs and dependent ground truth do
  not go to advisers. The three comparators share the same observation and
  authoritative plant digests. A uses threshold alerts. B adds deterministic
  symptom/trend hypotheses and Council previews. C adds the independent
  watchdog and transport checks. These are bounded family hypotheses, not
  unique root-cause or failure-mechanism identifications.
- **Unchanged admission**: First Council receives a synthetic projection of
  observed data, not true state. The adapter uses its existing services,
  conflict ranking and independent policy inspection, without minting
  a fixture grant. Measured Guardian refusals are **sampled policy-preview
  rejections**, not failed real authorizations, and can repeat across samples.
  A Guardian outage suppresses recommendations; it cannot grant by silence.
  Independent of the approaches, the authoritative synthetic comparison
  fixture invokes existing Breath fallback plus Garden hold on declared
  supervisory failures. C can request a diagnostic-worker restart in shadow
  only. Its two-request cap spans a run; it cannot spawn a real worker.
- **Counterfactual**: A selected reserve-power preview can trigger one
  isolated six-hour comparison per mission using a compiled no-lamp fixture
  through the inherited Garden gate. The two branches share a starting state
  and exogenous fault schedule and recompute dependent state separately.
  A plan packet never changes the authoritative plant. This comparison is
  descriptive; neither the preview nor the probe confers any authority.
- **Process recovery**: A separate operator-invoked local smoke test executes
  only the previously reviewed deterministic simulator. A prefix worker at
  tick 26 writes a versioned checkpoint with exact state, previous chain,
  fault history, simulation decision history and inert fixture history.
  Another child stages a tick-32 checkpoint and exits before replacement.
  An independent process resumes from the original pin to tick 72. A fourth
  process runs uninterrupted for comparison; resumed bytes and the full
  physical chain agree. No Council decision is reapplied as an effect.

## Checkpoint and watchdog limits

Checkpoints are bounded canonical JSON with an inner content hash and
optional external file pin (required by the plant continuation CLI). Strict
schema, sequence/duplicate-event controls and origin/clock binding fail
closed. Files are staged in the same directory, flushed and fsynced, then
atomically replaced; a POSIX parent sync is best-effort and Windows has
no equivalent claim. A staged prior writer never becomes the restore source.
The storage contract assumes one trusted writer and a local filesystem, not
concurrent writers, abrupt hardware power loss, a remote store, authenticity,
or production durability. Both expired and consumed histories are inert.

The [Rust watchdog](../native/first-crisis/README.md) is isolated, bounded and
std-only. It reports findings for missed heartbeats, stalled progress,
staleness, missing specialists, invalid output, expiration, Guardian loss
and exhausted budgets. It is not a control process or a safety controller.
Linux parity is on decision vectors, not shared-memory, timing, ABI, or
physical-hardware validation. Python remains the simulation reference.

Read [validation](FIRST-CRISIS-VALIDATION.md) for evidence pins, measured
failures and the non-promotion decision.
