# Board snapshot collection instructions

Collect Set 19 PvP fights for the board-comparison training loop. Choose footage
that contains champions or interactions with open entries in [gap list](../../data/rules/agents/gaps.data.json).
The collection skill is [collect](collect/SKILL.md).
Its `interval_seconds` parameter defaults to 5. Use 1, 2, or another positive
interval when requested. Save the chosen interval in each case. The trainer uses
the actual observed timestamps rather than an assumed five-second grid.

## Schedule and evidence

Use `0, interval_seconds, 2 * interval_seconds` through combat end. Include the
actual terminal board even when its time falls between scheduled observations.
The helper prints a schedule:

```sh
python3 -m training.collect --duration 27.3
python3 -m training.collect --interval-seconds 2 --duration 27.3
```

Check [the video registry](videos.md) and reserve a source
and game window before collection. Prefer clear, continuous fights and breadth
across relevant champions. Save the URL, Set 19 evidence, recording or patch
evidence, round, local media, source hashes, and full frames. An upload date does
not establish a recording date. Use one documented source-to-combat clock origin.
Keep edits, camera gaps, and speed changes explicit. Do not shift individual
checkpoints to improve simulator agreement. Keep difficult or partial footage.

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

Collection eligibility and simulator support are different. Retain tagged combat
augment fights. The combat engine has explicit augment rules. The board trainer still flags
combat-augment cases that its replay path does not consume. It does not fit
champion rules to compensate for omitted augment effects. Known noncombat augments do not cause that block. Tagging alone does
not implement an augment. Do not subtract guessed augment effects from labels.

## Full positions and stable tracks

Track every deployed unit on both teams, including summons and revived actors.
Use stable IDs throughout the fight. At each checkpoint, record every tracked
actor's identity, alive state, position, and visible HP, mana, shields, stars,
and items. Keep a dead actor in later records at its observed death location.
Record newly spawned actors with stable aliases. Do not merge duplicate champions.

The terminal snapshot contains every tracked actor, including units that died,
expired summons, and living units. Record each final position or confirmed death
hex. Review neighboring frames and the death moment when the end frame no longer
shows the unit. Never provide only the winner, remaining-unit count, or survivors.

Use `position: null` if the final or death hex is unknown. Preserve a last-seen
position and its timestamp in the frame's `unit_evidence`, rather than claim that
it is a final position. Unknown is preferable to an invented location. A revived
unit resumes its same track at the new visible position. Screenshots, bench units,
and Little Legends are not extra deployed combat actors.

## New case format

Save each case as `data/cases/[id].data.json` with `schema_version: 2`. The filename uses the case ID.
Existing schema-version-1 snapshots remain usable without fabricated new tags.
The following values illustrate the shape and are not observed game data.

```json
{
  "schema_version": 2,
  "id": "source_game_round",
  "source": {"kind": "video", "set": 19, "uri": "https://example.com/video", "patch": "19.1", "round": "2-1"},
  "collection": {"interval_seconds": 5},
  "boards": [
    [{"champion": "DA_Sett19", "star": 1, "position": [0, 3], "items": []}],
    [{"champion": "DA_Jax19", "star": 1, "position": [0, 3], "items": []}]
  ],
  "config": {"stage": 2},
  "augments": {
    "0": [{"id": null, "name": "Observed combat augment", "combat": true, "evidence": ["data/evidence/example/icon.jpg"]}],
    "1": []
  },
  "modifiers": {"reviewed": true, "unmodeled_effects": false},
  "snapshots": [
    {
      "t": 0,
      "units": [
        {"id": "0:0", "champion": "DA_Sett19", "alive": true, "position": [3, 3], "hp": null},
        {"id": "1:0", "champion": "DA_Jax19", "alive": true, "position": [4, 3], "hp": null}
      ],
      "evidence": ["data/evidence/example/start.jpg"]
    },
    {
      "t": 12.3,
      "terminal": true,
      "units": [
        {"id": "0:0", "champion": "DA_Sett19", "alive": true, "position": [4, 3], "hp": {"min": 300, "max": 500}},
        {"id": "1:0", "champion": "DA_Jax19", "alive": false, "position": [4, 4], "hp": 0}
      ],
      "unit_evidence": {"1:0": {"position_status": "confirmed_death_hex", "observed_t": 12.2, "frame": "data/evidence/example/death.jpg"}},
      "evidence": ["data/evidence/example/end.jpg"]
    }
  ],
  "assumptions": []
}
```

Fill the regular intermediate checkpoints as well. Starting board positions use
each player's local rows 0..3 and columns 0..6. Observations use global rows 0..7
and columns 0..6. IDs `0:0` and `1:0` mean the first starting unit on each side.
Optional `unit_map` maps visual aliases to those simulator IDs. Use explicit
`state` for known initial HP, mana, and mechanic counters. Use `boards: null` when
a defensible starting roster is missing. Do not invent units to make a replay run.

Omitted fields and nulls are unknown. An unlisted or occluded actor is not dead.
Numeric bounds support `min`, `max`, or both. Team `count` includes all living
combat actors. A team `champions` list contains living non-summon champions and
can use `partial: true` for a visible subset. These summaries supplement the full
per-unit records. They do not replace positions. Timings, damage, and stats do
not have a separate direct-measurement training path.

## Handoff

Review counts, track identity, both teams' augment ownership, clock continuity,
and all recorded positions against full frames. Never use simulator output as a
video label. Keep difficult footage with unknowns or a skip reason. Preserve the
historical source assignments in the video registry. New collections are training.
Report observed fights, timestamps, fully tracked units, unresolved tags, unknown
positions, and replay-ready cases separately. The trainer can retain a useful
observation even when its inputs or augment support prevent scoring.

Run `python3 -m training data/cases` for the handoff check. The
report stores augment tags, observed states, errors, and eligibility reasons.

All local paths are relative to the project root. Store source video under
`data/videos/` and frames under `data/evidence/`. Preserve raw media in its original
format. Store structured records as `[id].data.json`. Git ignores every `.data.json`
file and every local video. Do not place collected payloads inside `env/` or
`training/`. Keep enough evidence under `data/` to recheck every observation.
