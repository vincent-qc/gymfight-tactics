# Current project layout

The project has three main folders.
Folder names use lowercase words. Collection folders use `YYYY-MM-DD`. The retired experiments folder is deleted.

```text
env/
  agents/        environment rules and game instructions
  combat/        combat engine, champions, items, and traits
  game/          full match engine, Gymnasium, and PettingZoo
  lib/           shared paths, process limits, source audit, and version checks
  cli/           combat and match commands
  tests/         current checks
visualizer/      local board editor and replay viewer
training/
  agents/        review helpers, evidence contract and historical registry
  runner.py      board-comparison trainer
  compare.py     snapshot comparison
  collect.py     configurable collection schedule
  constraints.py source-fact guards
data/
  rules/         catalogs, game tables, gap registry, audits, and pinned sources
  examples/      runnable inputs
  baseline/      frozen source-fact baseline
  cases/         earlier retained board states
  evidence/      earlier retained frames and annotations
  YYYY-MM-DD/    new game manifests, cases/, evidence/, and runs/
  reviews/       local evidence, working copies and frozen review cases
  runs/          reports, replays, and frozen rule copies
```

Read [the simulator rules](rules.md) and [the gap list](../../data/rules/agents/gaps.data.json).
Read [the game guide](game.md) for match interfaces. The
[collection contract](../../training/agents/collection.md) and
[review skill](../../.agents/skills/tft-improve-combat/SKILL.md) describe annotation.

Run these commands from the project root:

```sh
python3 -m env.cli.combat data/examples/duel.data.json
python3 -m training
python3 -m training data/examples/training.data.json --seeds 0
python3 -m training --previous data/runs/RUN/report.data.json
python3 -m training.collect --interval-seconds 2 --duration 27.3
python3 -m visualizer.server
python3 -m env.cli.play --mode gym --seed 7
python3 -m env.cli.play --mode aec --seed 7
python3 -m unittest discover -s env/tests -t .
```

Gymnasium and PettingZoo require the packages in `env/game/requirements.txt`.
The public combat call remains `from env import simulate`. Shared paths come from
`env.lib.paths`. Evidence paths are relative to the project root.

Every local dataset record uses `[id].data.json`. Git ignores these files and all
local video. Review downloads are temporary. Shareable stage logs and core proposals live in `combat-reviews/`.
A fresh checkout requires a local copy of `data/rules/` to run the simulator and
`data/baseline/` for source guards. Cases and videos remain local datasets.
