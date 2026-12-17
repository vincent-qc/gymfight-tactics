# Calibrating against gameplay

The `training/` tools compare simulated fights with observed starting boards, intermediate snapshots, and explicit ending boards. Unseen state stays unknown, and cases with unresolved replay inputs remain flagged. This calibration workflow updates simulator behavior; it is separate from training an RL policy.

- [`$tft-improve-combat`](../.agents/skills/tft-improve-combat/SKILL.md) searches across rounds for evidence, trials candidate changes in isolation, fixes local rules and records each round in `combat-reviews/<video>.md`.
- [`$tft-update-core`](../.agents/skills/tft-update-core/SKILL.md) independently tests passed proposals from `combat-reviews/core/`. Strong paired improvements can qualify for automatic approval. Other proposals require independent review after the vote threshold.
- [Offline repair experiments](repair/README.md) prioritize exact ending boards and check local timing, damage, scaling, speed and movement in one run. Shared trials stay separate from adoption.
- [Evidence format](agents/collection.md) and [historical source registry](agents/videos.md)

Run from a checkout with local `data/rules/` and `data/baseline/`. Video review also needs FFmpeg on PATH or the `FFMPEG` environment variable. Include the Markdown log, relevant proposal, code and tests in a PR. Keep the JSON observations, evidence stills and trainer reports in local `data/`. Share matching review bundles separately with authorized core reviewers. The review helper removes its private video copy after checking the records.

## Timed equipment

For timed equipment, pass `item_events` to `simulate` or set it in the training
case's `config`. Keep the real starting board. Each event specifies a combat time,
unit and full inventory transition, for example
`{"t":1.65,"unit":"1:0","before":[],"after":["DA_Component_ChainVest"]}`.
The first tick at or after that time applies the change before queued actions.
Normal components and supported completed items can be granted or combined.
The simulator skips dead owners and inventory conflicts and logs the reason.
Quicksilver, tactician items, emblems, generated loot and other special grants
are excluded from timed additions. Video training still has a five-second cutoff.
See the [evidence contract](agents/collection.md) for legacy conversion.
