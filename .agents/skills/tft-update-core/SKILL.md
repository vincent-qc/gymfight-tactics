---
name: tft-update-core
description: Independently evaluate PASSED TFT shared combat proposals from the evidence ledger, including confirmed targeting and movement rules. Use for a separate core review after video audits, never for routine local fixes.
---

# Review one shared combat hypothesis

Run separately from the agents that submitted evidence. Read `env/agents/rules.md` and the specific entry in `combat-reviews/core/`. If no proposal has passed, report this and stop. Do not change thresholds, collect votes or promote your own proposal here.

```sh
python3 -B -m training.agents.review core CORE-short-slug
```

The command recomputes eligibility. Open rules require three supporting broadcasts, two champions, two independent agent runs and at least 75% support. Confirmed rules require five supporting broadcasts, three champions, three runs and 85%. One original source contributes at most one vote. Review all contrary evidence. Reject reuploads, repeated runs by the same reviewer presented as independent, conflicting attribution or stale rules. Check that the chosen rule really covers the behavior.

Inspect each returned stage's hashed frames, frozen board and independent notes. Cross-check the timestamped source links in the video logs and pinned sources. Local evidence is excluded from Git. If absent, obtain the matching verified review bundle or reverify the footage before a new review. Never count missing evidence or guess hidden inputs. The command fails closed if a required local bundle is unavailable.

A pass opens independent review. The submitting reviewers have already tested tentative patches. Reconstruct the first contradiction independently, then inspect each investigation, focused probe and `trials/<name>/candidate.patch`. Reproduce the paired results from the frozen build. Verify that the patch implements the exact proposed rule. Scrub earlier and later rounds in any order to find repetitions and counterexamples. Keep multiple observations from the same source together. Check joint outcomes within the same seed, especially for coupled movement or targeting. Investigate contradictory evidence, test viable competing explanations and add failing focused tests and negative controls. Document any missing evidence that prevents a conclusion.

The video reviewer may have already recorded an automatic decision for a strong paired improvement. Preserve closed decisions. Use this independent workflow for remaining passed proposals. Compare the smallest shared patch against all voting cases plus the full available independent regression and holdout sets, including other champions and both sides. Use the same frozen case paths, comparator and seeds 0 1 2 with `python3 -m training ... --output BEFORE` then `python3 -m training ... --previous BEFORE/report.data.json --output AFTER`. Keep both reports. Changes to scoring geometry require rescoring both sides with a common comparator. If impossible, defer. Never weaken source guards, mutate labels, overwrite the baseline or alter pinned coefficients to force a win.

Run `python3 -m unittest discover -s env/tests -t .`, source and timing guards. Inspect winner, survivor, position, event order and per-seed regressions. Keep a change only when the causal tests pass and independent data supports it without unexplained material regressions. If an accepted rule was wrong, record the evidence and new confidence in the project rules. A contradiction to a fixed source requires separate source review. Restore only your own experiment when unsuccessful.

Write a local decision JSON with `outcome` (ACCEPTED, REVERTED or REVISE), `reason`, `tests`, `evidence_check`, `regressions`, `holdout`, `before` and `after`. Use single-line summaries and report file paths. REVISE is for an inconclusive hypothesis without a retained change. Record the decision after applying or restoring the measured build.

```sh
python3 -B -m training.agents.review core CORE-short-slug path/to/decision.data.json
```

Keep votes and decision history. Cite the original video logs from the proposal review. A revised hypothesis gets a new ID referencing its predecessor. Report evidence, tests, tradeoffs and final status. Leave the proposal pending when required inputs are missing. Do not commit or publish unless requested.
