# Evidence contract for video reviews

Use [tft-improve-combat](../../.agents/skills/tft-improve-combat/SKILL.md) from the project root.
A review covers one original broadcast. Log each screened round, including
skips, under its own heading in `combat-reviews/<video>.md`. Historical rollout
quotas and multi-agent reservations do not apply. Consult [prior sources](videos.md)
and keep holdout games separate. Skip unsupported PvE. Reject edits,
obscured events and missing inputs. Do not change a replay label to fit a model.

An observation gap excludes an unreliable case from scoring. A simulator gap
requires investigation. Seek earlier and later examples, isolate the first
disagreement and test a tentative correction. When the full fight is unusable,
preserve independently verifiable observations with a focused probe and the
exclusion reason. These fragments cannot enter training or vote. Retain
negative results and check alternative explanations before cleanup.

## Starting-board gate

Find the last stable formation before movement. Verify both complete rosters,
stars, equipped items, local hexes, selected augments and persistent state.
Use a champion panel, matched model or portrait. Identify item ownership from
the actor's slot and equip action. An item tooltip footer can be a recommendation.
An offered augment card does not prove selection. Resolve icons from the
appropriate player's selected panel. Skip uncertain fights. Use the same
source-to-combat time mapping for every event and keep explicit uncertainty.

## Schedule and evidence

Use `0, interval_seconds, 2 * interval_seconds` through combat end. Include the
actual terminal board even when its time falls between scheduled observations.
The helper prints a schedule:

```sh
python3 -m training.collect --duration 27.3
python3 -m training.collect --interval-seconds 2 --duration 27.3
```

Check [the video registry](videos.md) and reserve a source
and game window via the review log. Prefer clear, continuous fights and breadth
across relevant champions. Save the URL, Set 19 evidence, recording or patch
evidence, round, local media, source hashes, and full frames. An upload date does
not establish a recording date. Use one documented source-to-combat clock origin.
Keep edits, camera gaps, and speed changes explicit. Do not shift individual
checkpoints to improve simulator agreement. Log skips without retaining source video.

## Augments on each side

Combat augments are allowed in collected footage. Tag all selected augments on
both sides as they stand for this combat. Inspect the left-side augment icons.
Preserve the full frame, icon crop, player ownership, and identification evidence.
An unambiguous icon match is enough. Do not confuse the trait list with augments.
Record an ID or name and `combat: true`, `false`, or `null` when unresolved.

Use `augments: {"0": [...], "1": [...]}`. An empty side list means confirmed no
selected augments. A null side means unknown selections. An unresolved visible
slot can use null ID, name, and combat classification with its evidence. Never
turn an unidentified icon into an empty list. Keep item, trait, upgrade, and prior
state uncertainty separate under `modifiers` and `assumptions`.

Only use recognized augments with complete context on both sides. The trainer passes known combat tags to the existing engine after
it validates their rules and required context. If a rule needs match-specific
inputs, record those inputs under the tag's `state` with evidence. Unknown rules,
missing context, and conflicting combat classifications block the comparison.
Known item-grant and economy augments remain part of the starting-board review.
Do not fit champion rules to compensate for an omitted augment or guessed context.

## Full positions and stable tracks

Track every deployed unit on both teams, including summons and revived actors.
Use stable IDs throughout the fight. At each checkpoint, record every tracked
actor's identity, alive state, position, and visible HP, mana, shields, stars,
and items. Keep a dead actor in later records at its observed death location.
Record newly spawned actors with stable aliases. Do not merge duplicate champions.

The ending board is mandatory and is the last snapshot with `terminal: true`.
It contains every tracked actor from both teams, including units that died,
expired summons, and living units. Record alive state, stars, equipped items,
and each final position or confirmed death hex. A winner or survivor summary
alone is not an ending board. A combat sample without this board is incomplete. Review neighboring frames and the death moment when the end frame no longer
shows the unit. Never provide only the winner, remaining-unit count, or survivors.

Use `position: null` if the final or death hex is unknown. Preserve a last-seen
position and its timestamp in the frame's `unit_evidence`, rather than claim that
it is a final position. Unknown is preferable to an invented location. A revived
unit resumes its same track at the new visible position. Screenshots, bench units,
and Little Legends are not extra deployed combat actors.

## New case format

Save the raw case as `$W/$S/observed.data.json` with `schema_version: 2`. The helper creates the separate frozen replay case.
Existing schema-version-1 snapshots remain usable without fabricated new tags.
The following values illustrate the shape and are not observed game data.

```json
{
  "schema_version": 2,
  "id": "tv_123456_g001_r21",
  "source": {"kind": "video", "set": 19, "uri": "https://www.twitch.tv/videos/123456", "game_id": "tv_123456_g001", "source_origin_seconds": 100.0, "patch": "19.1", "round": "2-1"},
  "collection": {"interval_seconds": 5},
  "boards": [
    [{"champion": "DA_Sett19", "star": 1, "position": [0, 3], "items": []}],
    [{"champion": "DA_Jax19", "star": 1, "position": [0, 3], "items": []}]
  ],
  "config": {"stage": 2},
  "augments": {
    "0": [],
    "1": []
  },
  "modifiers": {"reviewed": true, "unmodeled_effects": false},
  "snapshots": [
    {
      "t": 0,
      "units": [
        {"id": "0:0", "champion": "DA_Sett19", "star": 1, "items": [], "alive": true, "position": [3, 3], "hp": null},
        {"id": "1:0", "champion": "DA_Jax19", "star": 1, "items": [], "alive": true, "position": [4, 3], "hp": null}
      ],
      "evidence": ["frames-example/00001.jpg"]
    },
    {
      "t": 4.3,
      "terminal": true,
      "units": [
        {"id": "0:0", "champion": "DA_Sett19", "star": 1, "items": [], "alive": true, "position": [4, 3], "hp": {"min": 300, "max": 500}},
        {"id": "1:0", "champion": "DA_Jax19", "star": 1, "items": [], "alive": false, "position": [4, 4], "hp": 0}
      ],
      "unit_evidence": {"1:0": {"position_status": "confirmed_death_hex", "observed_t": 4.2, "frame": "frames-example/00011.jpg"}},
      "evidence": ["frames-example/00012.jpg"]
    }
  ],
  "assumptions": []
}
```

Fill the regular intermediate checkpoints as well. Starting board positions use
each player's local rows 0..3 and columns 0..6. Observations use global rows 0..7
and columns 0..6. IDs `0:0` and `1:0` mean the first starting unit on each side.
Optional `unit_map` maps visual aliases to those simulator IDs. Use explicit
`state` for known initial HP, mana, and mechanic counters. Legacy partial evidence
may retain `boards: null`, but it is blocked or stale data. New combat cases
require both verified starting boards before periodic annotation. Do not invent
units to make a replay run.

Omitted fields and nulls are unknown. An unlisted or occluded actor is not dead.
Numeric bounds support `min`, `max`, or both. Team `count` includes all living
combat actors. A team `champions` list contains living non-summon champions and
can use `partial: true` for a visible subset. These summaries supplement the full
per-unit records. They do not replace positions. Timings, damage, and stats do
not have a separate direct-measurement training path.


## Review storage and item timing

Use `tv_<vod_id>` or `yt_<exact_video_id>` and a game ordinal from the source,
such as `g001`. Stage folder `g001_2-1` maps to case `tv_123456_g001_r21`.
Keep raw inputs in `data/reviews/<run>/<stage>/` with review notes, source
times, retained stills and comparison reports. All payloads remain local.
Do not overwrite historical JSON. Old video paths are provenance only.

Provide inventories for each tracked starting actor at every checkpoint.
Record the exact actor and time for equips on either side. Include an
observation at or before 5 seconds showing all early equips. Through 5.000 s
inclusive the review helper keeps the original inventories and schedules
`config.item_events` with combat seconds, unit ID, before and after inventories.
Use `replaces` on a review equip when it consumes a held component. Verify
the recipe, the resulting item and every later inventory on that unit. Keep
a frame bracket for every change. Skip later, unsupported or uncertain grants.
Unscheduled gains remain blocked. Timed fights are diagnostic controls and
cannot independently vote on core mechanics.

For older normalized cases, use
`python3 -B -m training.timed_items CASES --output NEW --timing midpoint`.
Use fresh output paths with `early` and `late` to test bracket sensitivity.
This reads `inventory_changes` or `equip_adjustments`, restores the initial
inventory, and checks the evidence against the original final loadout. Keep
the archived case unchanged. Check that replays emitted each expected equip
and disclose skipped events, assumptions about equip effects, and sensitivity.
