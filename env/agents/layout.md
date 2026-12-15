# Current project layout

The root README is intentionally blank. The current version lives entirely in
`env`. All folders use one word. The retired experiments folder is deleted.

```text
env/
  agents/        environment rules, gap checklist, and game instructions
  combat/        combat engine, champions, item rules, and trait rules
  game/          full match engine and optional Gym interface
  training/      board-comparison runner and its local data
    agents/      collection instructions, collector skill, and video registry
    baseline/    frozen source-fact baseline
    cases/       observed board states
    evidence/    annotated frames and retained source observations
    media/       source video
    runs/        future comparison outputs and frozen rule copies
  lib/           shared paths, process limits, versioning, and source audit
  cli/           combat and match command entrypoints
  data/          catalogs and pinned source data
  examples/      runnable input examples
  tests/         all current checks
  visualizer/    local board editor and replay viewer
```

Read [rules.md](rules.md) and [gaps.json](gaps.json) for confirmed and open mechanics.
Read [game.md](game.md) for match and Gym usage. Read the
[collection contract](../training/agents/collection.md) for training evidence and
the [collector skill](../training/agents/collect/SKILL.md) for delegated collection.

Run commands from the directory that contains `env`:

```sh
python3 -m env.cli.combat env/examples/duel.json --output env/training/combat.json
python3 -m env.training
python3 -m env.training env/examples/training.json --seeds 0
python3 -m env.training --previous env/training/runs/RUN/report.json
python3 -m env.training.collect --interval-seconds 2 --duration 27.3
python3 env/visualizer/server.py
python3 -m env.cli.play --mode match --seed 7
```

The optional Gym interface needs `python3 -m pip install -r env/game/requirements.txt`.
After that, `python3 -m env.cli.play --mode gym --seed 7` runs a rollout. Run the
complete checks with `python3 -m unittest discover -s env/tests -t .`.

The public combat call remains `from env import simulate`. Shared paths come from
`env.lib.paths`. Every collected media and evidence path is relative to the `env`
folder. Trainer input data and run outputs do not enter simulator fingerprints.
Source facts remain guarded against the relocated frozen baseline. The hierarchy
revision changes code locations and metadata paths, not game constants.
