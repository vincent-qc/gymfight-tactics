# Current project layout

The root README is intentionally blank. The project has three main folders.
All folder names use one word. The retired experiments folder is deleted.

```text
env/
  agents/        environment rules and game instructions
  combat/        combat engine, champions, items, and traits
  game/          full match engine, Gymnasium, and PettingZoo
  lib/           shared paths, process limits, source audit, and version checks
  cli/           combat and match commands
  tests/         current checks
  visualizer/    local board editor and replay viewer
training/
  agents/        collection contract, collector skill, and video registry
  runner.py      board-comparison trainer
  compare.py     snapshot comparison
  collect.py     configurable collection schedule
  constraints.py source-fact guards
data/
  rules/         catalogs, game tables, gap registry, audits, and pinned sources
  examples/      runnable inputs
  baseline/      frozen source-fact baseline
  cases/         collected board states named [id].data.json
  evidence/      frames and retained annotations
  videos/        local source video
  runs/          reports, replays, and frozen rule copies
```

Read [the simulator rules](rules.md) and [the gap list](../../data/rules/agents/gaps.data.json).
Read [the game guide](game.md) for match interfaces. The
[collection contract](../../training/agents/collection.md) and
[collector skill](../../training/agents/collect/SKILL.md) describe annotation.

Run these commands from the project root:

```sh
python3 -m env.cli.combat data/examples/duel.data.json
python3 -m training
python3 -m training data/examples/training.data.json --seeds 0
python3 -m training --previous data/runs/RUN/report.data.json
python3 -m training.collect --interval-seconds 2 --duration 27.3
python3 env/visualizer/server.py
python3 -m env.cli.play --mode gym --seed 7
python3 -m env.cli.play --mode aec --seed 7
python3 -m unittest discover -s env/tests -t .
```

Gymnasium and PettingZoo require the packages in `env/game/requirements.txt`.
The public combat call remains `from env import simulate`. Shared paths come from
`env.lib.paths`. Evidence paths are relative to the project root.

Every structured record uses `[id].data.json`. Git ignores these files and all
local video. Videos retain their original media format under `data/videos/`.
A fresh checkout requires a local copy of `data/rules/` to run the simulator and
`data/baseline/` for source guards. Cases and videos remain local datasets.
