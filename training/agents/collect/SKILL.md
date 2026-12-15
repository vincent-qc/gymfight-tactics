---
name: collect
description: Collect TFT Set 19 video board states with stable unit positions and per-side augment tags for the local simulator trainer.
metadata:
  default-interval-seconds: 5
---

# Collect board states

Read [the collection contract](../collection.md) before work. Use this
skill for video annotation, not simulator edits or a direct timing-measurement
training method. Choose fights relevant to open [gaps](../../../data/rules/agents/gaps.data.json).

`interval_seconds` defaults to **5**. An invocation can override it, for example
`collect interval_seconds=1` or `collect interval_seconds=2`.
Honor any supplied positive interval. Record it in `collection.interval_seconds`.
Use `python3 -m training.collect --interval-seconds N --duration T` from the project
root for scheduled timestamps. Include combat start and the actual terminal time.

Keep full tracks for both teams at every checkpoint, including dead units and
summons. The terminal board includes every actor's final or observed death hex.
Use explicit null positions for unknowns. Keep last-seen positions and evidence
separate from confirmed final positions. Counts and winner labels are insufficient.

Combat augments are allowed. Identify and tag selections on both sides from
left-side icons or tooltips. Preserve ownership, identity evidence, and unknowns.
Do not discard a fight because it has a combat augment. Simulator support is a
separate readiness flag, not a reason to erase or alter observations.

Save schema-version-2 cases as `data/cases/[id].data.json`, with the case ID as the filename. Preserve source frames,
clock alignment, hashes, and the video reservation. Do not fabricate starting
boards, infer dead units from occlusion, or use predictions as annotations.
Skip hard-to-find footage with a reason. Return coverage and unknowns, not a claim
that every saved case is executable. Use the collection contract's handoff check.
