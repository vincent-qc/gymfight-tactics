# Harness verification

The complete harness and simulator checks passed on December 14, 2026.
The results establish infrastructure behavior, not agreement with TFT combat.

## Automated checks

The simulator and harness suites passed 50 tests:

```sh
python3 -m unittest env.test_combat env.test_overtime env.test_arrangement env.test_harness
```

The visualizer integration suite passed two tests:

```sh
python3 -m unittest discover -s env/visualizer
```

The harness tests cover evidence revisions, source-group split isolation, unknown
labels, verified video input requirements, media retention, record integrity,
confidence and tolerance, event observations, candidate isolation, stale patches,
pinned model integrity, verification fixture versions, replay-cache reuse,
regression gates, score binding, stale approvals, live apply protection, promotion
history, holdout isolation, worker failures, timeouts, and memory limits.

A runtime-broken Python candidate fails the real simulator suite before it can
reach an external scorer or promotion. The tests also verify that a failed memory
monitor stops its worker. Rule-dispatch tests use synthetic effect values so they
do not freeze champion or item coefficients that the harness needs to fit.

## Synthetic end-to-end run

The retained summary is [verified_demo.json](../../experiments/updates/verified_demo.json).
It identifies the complete demo bank, proposal request, evaluations, score response,
and promoted model. The demo bank remains separate from real evidence.

| Check | Result |
| --- | --- |
| Injected Jax packet error | Half of the fixture's correct coefficient |
| Corrective candidate simulator checks | Passed all 32 checks |
| Mean training loss | 0.5 to 0 |
| Mean regression loss | 0 to 0 |
| External score response | Accepted and bound to the exact evaluation |
| Promotion | Selected the corrected pinned model |
| Worsening candidate simulator checks | Passed all 32 checks |
| Worsening candidate data gate | Rejected for insufficient training improvement |
| Live combat-rule edits | None |
| Real evidence bank | Initialized with zero active cases |

The scoring response in this demonstration is a synthetic fixture. It does not
represent an independent agent's assessment of real TFT mechanics. The harness
prepares and consumes agent request and response files without an agent service.
The immutable evaluation report records its initial status. The separate score
record and promotion history record the later decision and selected model.

The summary also records the sampled worker process-group memory peak. That
measurement covers this small demonstration. It does not predict every board's
memory use or include the Codex application's memory.
