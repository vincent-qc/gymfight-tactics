---
name: tft-improve-combat
description: Review TFT Set 19 footage with one agent, verify fights, investigate every mismatch across rounds, test tentative fixes, propose shared rule changes and write one PR-ready Markdown log per video. Use for video audits or iterative combat improvements.
---

# Improve combat from one video

Work alone. Run from the repository root. Read `env/agents/rules.md`, `training/agents/collection.md` and `training/agents/videos.md`. Use the project catalogs and baseline. Do not import another agent's labels or read proposal votes before recording your independent observations. One original broadcast per pass. Repeat for the requested number of videos. No commits, uploads or PR creation unless requested.

## Screen first

Select an unused training window or the user's source. Check the registry, existing review filenames and original broadcast for reuploads. Preserve splits. Use the original YouTube or Twitch URL, a lawful local copy or permitted download, and the same agent session ID throughout this invocation. Use the same ID across videos in the same session. Never generate a fresh agent ID per stage. Use one checkout. Navigate the broadcast in any order. Seek backward or forward, pause, replay, frame-step, jump between rounds and return to earlier events as often as useful. Keep round IDs and source timestamps independent of viewing order.

```sh
review() { python3 -B -m training.agents.review "$@"; }
W=$(review begin "$URL" "$OFFSET" "$AGENT_RUN")
S=g001_2-1
```

OFFSET is the original source second corresponding to the start of the file, normally 0. Place only the new private working copy at `$W/source.mp4`. Never move, link or delete a supplied original or a shared asset. Preserve playback speed and timestamps. FFmpeg must be on PATH or set FFMPEG to its executable. Use only the actual game ordinal and HUD round. Screen every candidate, including 1-1 when visible. No rollout quota. Prefer early clear fights.

Log every screened round. Exclude a source from scoring if the patch, editing or visibility prevents reliable interpretation. Exclude an affected fight from scoring and voting for any of the following reasons. An exclusion does not close a visible contradiction.

- Missing start, terminal, dropped interval, camera switch, speed change, obscured event, uncertain clock, identity, star, owner, hex, state, or unresolved modifier. Never interpolate. Exclude unsupported PvE and unresolved mechanics that could account for the discrepancy. Investigate the mechanic separately. Check applicable open gaps including wildcard entries. An unrelated open question elsewhere in the catalog is irrelevant.
- Unknown, misclassified or unsupported selected augment on either team, missing required state, or uncertain evidence that a team has none. Recheck every active selection each fight. Skip all later fights affected by a persistent unsupported selection.
- Any equip on either side after 5.000 combat seconds or with ambiguous timing across that boundary. Through 5.000 inclusive, record exact ownership and timing and replay the actual inventory change at that time. Keep the observed initial inventory. Skip an interaction the early equip could explain. Approximate fights cannot vote.

## Search across rounds

Keep a working list of every distinct mismatch, including those noticed before replay. Group downstream symptoms only when one earlier divergence explains them. Keep the private video until each has an outcome. A known simulator gap, a shared rule, RNG or a failed first guess is never sufficient reason to close one.

- Map appearances of the actor, effect or analogous mechanic across both sides. Seek the clearest examples first. Search earlier and later rounds for repeats, changes in conditions and cases where the proposed effect should be absent. Check available same-patch training evidence if the video is thin. Keep holdouts separate. Record searched windows and missing opportunities even when no second example exists.
- Rewatch the lead-in and aftermath. Bracket transitions between last unchanged and first changed frames. Recheck identity, clock, animation, attack and cast timing, item and augment effects, and occlusion. Preserve uncertainty. Multiple events from one broadcast test predictions but still contribute at most one vote per proposal.
- Save as many windows as needed under their actual rounds, before or after freezing, **before closing the round**. Each call saves a separate hashed manifest. Use original seconds, at most 45 seconds per window, default interval 0.1 s with dense frames near the midpoint.

```sh
review scrub "$W" "$S" "$LATER_START" "$LATER_END" 0.1
review scrub "$W" "$S" "$EARLIER_START" "$EARLIER_END" 0.05
```

When an excluded round has no independently verifiable discrepancy or useful window, use `review skip "$W" "$S" "timestamp and concrete reason"`. For a useful fragment, keep the exclusion, scrub it and follow the focused test path below. Never infer missing state, score a partial fight or treat a confounded event as causal proof.

## Verify and freeze

For each scored fight inspect the entire interval continuously at least once, including preparation and both augment panels. Reconstruct both boards before simulation. Pin the earliest observable event of interest between start and terminal, all in original source seconds.

```sh
review capture "$W" "$S" "$START" "$END" "$EVENT"
D="$W/$S"
```

The helper checks decoded presentation times and saves full frames at half-second intervals plus a dense window. Inspect the saved frames again without using simulator predictions. Recheck actor tracks and owners from at least two surrounding frames. Save extra stills for pre-fight panels and equip actions in the stage directory as needed. Cite their filenames and source seconds. A valid hash alone never establishes visual truth. If the event changes, inspect it densely before relying on it. If full evidence is insufficient, return to screening and preserve any independent diagnostic evidence.

Write `$D/observed.data.json` using the [case contract](../../../training/agents/collection.md) and the raw visible inventories. Write `$D/review.data.json` using this shape, replacing every example string with specific evidence.

```json
{
  "continuous": true, "gaps": [], "inventory_reviewed": true, "context_verified": true,
  "side0": "Player roster, selected augments, context, frame and time",
  "side1": "Enemy roster, selected augments, context, frame and time",
  "patch_evidence": "Recording or patch evidence and applicability",
  "observed": "Event, actor, victim and source seconds",
  "recheck": "Independent second viewing, before and after frame IDs and alternative ruled out",
  "event_frames": ["frames-example/00012.jpg", "frames-example/00014.jpg"],
  "extra_frames": [], "equips": []
}
```

Use real stage-relative filenames from `capture.data.json` for event_frames immediately before and after the event, within one second of each other. Include the nearest capture frame in each snapshot’s `evidence` list. List any additional panel or item evidence stills under extra_frames so their hashes are verified too. Each early equip is an object like `{"t":4.8,"unit":"1:0","item":"DA_AdaptiveHelm","evidence":"source second and frame"}`. Record combat seconds in t. Order events by time. Include `replaces` with the held component ID when completing an item. Preserve the observed before and after inventory. Verify `item_equip` events and investigate any `item_equip_skipped` in the replay. For historical evidence with timing brackets, use the [conversion instructions](../../../training/agents/collection.md#review-storage-and-item-timing) and compare both endpoints. Check and freeze before editing any code. Resolve a gate failure from footage or exclude the fight before scoring. Never bypass it by inventing a field or changing an existing label.

```sh
review check "$W" "$S"
python3 -m training "$D/case.data.json" --seeds 0 1 2 --output "$D/before"
```

Include affected historical regression cases in both commands when available. Use identical case lists. Inspect the first mismatch, cause and counterexamples. Separate RNG, uncertain context and actor mapping from implementation errors. Reopen the source around any earlier divergence and verify it before attributing a downstream outcome.

## Investigate every discrepancy

1. Trace the earliest causal difference to the relevant runtime branch and pinned sources. State what the current rule predicts, the smallest plausible change and a competing explanation. Give an observation that would separate them. Make predictions before looking at the next example. Preserve supporting and contrary examples with source times and frame references.
2. Build and run a tentative fix whenever testable, including for confirmed shared behavior. Test the triggering example, a second occurrence when available and a negative control. Use identical inputs and paired seeds. Check the joint event on each seed. Two units matching separately on different seeds do not reproduce a formation. For a periodic effect, test timing against attack or cast triggers, repeated states and intervals that contradict the apparent cadence. Do not infer an effect's magnitude from its animation.
3. Compare causal events, timing, per-case loss, positions, survivors and winner flips. For stochastic differences expand the same seed range on both builds and report denominators. Check related historical cases. Investigate regressions and try the next discriminating alternative while evidence remains. Avoid fitting a single clip or selecting lucky seeds.
4. Close each independent issue with its evidence, trial, improvements, regressions and remaining uncertainty. If no meaningful trial is possible, document the precise missing observation, searches and alternatives attempted, and what evidence would unblock it. A ledger entry alone never completes an investigation.

### Isolated candidate

For a checked replay, use a new name for each speculative variant. Change only the printed private runtime copy. Keep pinned facts, scoring, labels and baseline fixed.

```sh
review isolate "$W" "$S" reach
# Edit the returned directory's affected combat Python file, then run
review experiment "$W" "$S" reach
```

Keep the diff and reports in `$D/trials/reach/`. Compare the submitted candidate against the baseline before reading existing votes. For shared rules such as targeting, reach, movement and ordering, retain the tentative patch **only in isolation**. After independent diagnosis, consult `combat-reviews/core/` and reuse an exact proposal or create a distinct ID. Submit supporting or contrary evidence only with a measured paired trial. Keep duplicates as observations. Check automatic approval after recording the trial. Otherwise leave the patch isolated for the separate core updater.

### Partial evidence or focused test

For an isolated observable, run a small reproducible probe against the existing code and candidate using measured inputs. Keep the script, observations and a stage-local `probe.data.json` with single-line `method`, `baseline`, `candidate` and `counterexample` strings. Include measurements, assumptions and controls. Use this even on an excluded fight when the event is independent of missing inputs. A probe alone cannot justify a core vote.

### Record the investigation

For each mismatched or diagnostic round write `$W/$S/investigation.data.json` with single-line strings. Cover all distinct discrepancies in the round. Cite additional trials and related rounds in the summaries.

```json
{
  "hypothesis": "Current rule, causal branch and predicted change",
  "search": "Earlier and later windows, frames, repeats and missing opportunities",
  "alternative": "Competing explanation and discriminating test",
  "counterexample": "Contrary observations, controls and regressions",
  "outcome": "Measured results, remaining uncertainty and disposition",
  "trial": "reach"
}
```

Use `trial` for the isolated candidate (required for proposals), `probe` for a focused report filename, or both. For a local fix or reversion the paired reports below suffice. Otherwise only a concrete `blocker` as described above can replace a test. For an excluded fragment, finish the round with `review investigate "$W" "$S" "source seconds and exclusion reason"` and omit the scored steps. This retains diagnostic evidence without a training case or vote.

### Scored outcomes

For a demonstrated local champion, item or trait error, add a failing focused regression and a counterexample. Apply the smallest local correction. Recheck source guards, timings and affected fights. Restore only your own speculative edit if unsupported or harmful. Disclose mixed results. Keep fixed source facts intact. Use `matched` only for genuine agreement across the baseline seeds. Use `observed` for investigated but unresolved differences, including ones ineligible to vote.

For a live local trial, include the same cases and run the following before reverting any speculative edit.

```sh
python3 -m training "$D/case.data.json" --seeds 0 1 2 --previous "$D/before/report.data.json" --output "$D/after"
```

Write `$D/result.data.json` with single-line fields. Use action `fixed`, `reverted`, `matched`, `observed` or `proposed`. State explicitly when there was no change, no test, no improvement or no regression. Cite exact events, files and test names. Include proposal only for a vote, using the applicable ID from `data/rules/agents/gaps.data.json`, the actor's canonical ID and the same current and proposed wording as existing votes.

```json
{
  "action":"proposed", "simulated":"First difference by seed and combat second",
  "change":"What changed or why only a proposal", "improved":"Measured positives",
  "regressed":"Measured negatives and open risks", "tests":"Checks and outcomes",
  "proposal":{"id":"CORE-short-slug","rule":"targeting_order","champion":"DA_Taric19",
              "current":"Current behavior","proposed":"Testable alternative","supports":true}
}
```

```sh
review record "$W" "$S"
```

### Automatic approval of shared improvements

For every supporting proposal against an open rule or confirmed project estimate, run the full available training panel if enough independent controls exist. Keep the proposal provisional while testing. Include every voting fight unchanged and at least 25 other distinct fights from three other broadcasts. At least 15 controls must have no timed or approximate equipment. Compare the same verified cases on seeds 0, 1, 2 against the current and isolated builds. Restore known equipment timing first. Check early and late estimates and disclose sensitivity. Do not cherry-pick the panel, use holdouts for tuning, override source guards, change unrelated behavior, or lower the thresholds after seeing a result.

```sh
review autoapprove "$ID" "$BEFORE/report.data.json" "$AFTER/report.data.json"
```

The helper requires at least 10% relative loss improvement on the voting fights and 3% on controls, fewer mismatches on both, lower loss without timed items, at least two thirds of controls improving and at most three percentage points of winner accuracy lost. Contrary votes and fixed source rules require the independent process.

On AUTOAPPROVED, apply the exact measured change without waiting for more votes or user permission. Check that the diff implements the proposal. Add focused regression tests and negative controls, run the full suite, confirm the event improvement and document regressions. Restore your edit if verification fails. Record the tested live build by running the command again with a final quoted argument summarizing tests and tradeoffs. Update the rule notes and append the decision to the video log outside existing receipts. If blocked or NEEDS_REVIEW, keep investigating and preserve the candidate for ordinary voting.

Before cleanup, revisit every open question and check the log against the working list. For a previously logged checked stage without a vote, preserve the original result and receipt. One follow-up can use `followup.data.json` and `followup-investigation.data.json` with the same schemas and `review record` against the original evidence and matching build. For new footage of a closed stage use a fresh working copy with the same broadcast identity. The log groups follow-ups under the existing round heading.

```sh
review finish "$W"
```

Read the rendered `combat-reviews/<video>.md` and any changed proposal. One section per round, including skips. Keep PR changes limited to that log, relevant proposal files, code and tests. Never commit local cases, screenshots or video. Finish verifies receipts and retained evidence before deleting only this work directory's private download. If cleanup fails, repair the missing record or report the blocker. Report counts, skipped reasons, mixed outcomes, removed bytes and any PASSED IDs ready for a separate core review.
