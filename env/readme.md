# Self-contained Set 19 environment

Everything required by the current simulator, trainer, collection skill, and
visualizer lives in this `env` folder. Copy the folder into any project and use
system Python 3.9 or newer. The sibling archive folder is optional. You can delete it. No model weights, virtual environment, or external Python package is
required for simulation or board comparisons.

```text
env/
  champions/             champion behavior modules
  item_rules/            item behavior modules
  trait_rules/           trait behavior modules
  data/                  fixed catalogs and pinned sources
  skills/collect-boards/ collection instructions
  training/
    baseline/            frozen source-fact baseline
    cases/               current board observations
    evidence/            source frames and original annotations
    media/               source video
    runs/                new comparisons and rule snapshots
    videos.md            source registry
  visualizer/            local editor and replay viewer
  examples/              runnable board and synthetic training examples
```

Run these commands from the directory that contains `env`:

```sh
python3 -m env.run env/examples/duel.json --output env/training/combat.json
python3 env/visualizer/server.py
python3 -m env.train
python3 -m env.train --previous env/training/runs/RUN_ID/report.json --note "Adjusted an unsourced delay"
```

The trainer defaults to `env/training/cases` and writes new runs under
`env/training/runs`. It runs each fight continuously from fixed starting boards
and compares only observed board fields at their actual timestamps. After a rule
edit, use the same data and seeds with `--previous`. Read the signed errors,
relevant gaps, and per-fight improvements or regressions. It does not edit rules
or promote an update automatically. Source guards protect known facts.

Each run includes frozen inputs, isolated rules, errors, and per-seed replays.
Sequential CPU workers default to a 30-second wall limit and a 512 MB process-group
budget. Use `--timeout`, `--memory-mb`, or `--seeds` to change execution settings.
Training artifacts are excluded from simulator hashing and rule snapshots.

Read [decisions.md](decisions.md) for the accepted rules and [gaps.json](gaps.json)
for open questions. [Collector instructions](data_collection.md) define the data.
Local media and evidence paths in cases are relative to this `env` folder.
[The source registry](training/videos.md) prevents duplicate game collection.

The collection interval defaults to five seconds and can be 1, 2, or another
positive value. New cases tag augments on each side and retain full position
tracks, including dead actors and the terminal board. Augment support in the
combat engine does not replace a complete input-context and trainer-readiness
review. The current board trainer flags combat-augment cases it does not replay.

Four retained video trajectories contain 19 observation timestamps. They remain
blocked by missing starting boards or modifier reviews. No missing positions or
augment labels were invented. The runnable format example is explicitly synthetic:

```sh
python3 -m env.train env/examples/training.json --seeds 0
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest env.test_train env.test_combat env.test_overtime env.test_arrangement env.test_constraints env.test_formulas env.test_official env.test_timing env.test_set19_reference env.test_augments
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s env/visualizer
```

The score averages observed fields, seeds, then fights. It uses absolute count or
identity error, hex position distance, HP and shield error per 100 points, and mana
error per 10 points. Intervals have zero error inside their bounds. Unknown fields
are omitted. A completed combat keeps its terminal state at later observations.
A truncated debugging run cannot predict later states. Passing checks establishes
implementation behavior, rather than full live-client agreement.
