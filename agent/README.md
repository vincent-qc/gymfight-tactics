# Imitation learning

Run from the repository root with the simulator's local rule catalogs available.
Install dependencies with `python -m pip install -r agent/requirements.txt`.
Run checks with `python -m unittest agent.test_agent agent.test_cli -v`.

## Training CLI

From the repository root, point the command at a folder of labeled NPZ
episodes or supply individual files. The folder is scanned non-recursively.

```sh
python -m agent data/agent/demos -o data/agent/run1 --epochs 20
python -m agent --resume data/agent/run1
python -m agent --help
```

During training type a command and press Enter.

| Command | Effect |
| --- | --- |
| `status` | Print progress at the next update or rollout decision |
| `save` | Save the latest checkpoint and continue |
| `stop` or Ctrl-C | Finish the current update, save and exit |

Wait for the saved message before closing the terminal. Commands are checked
between optimizer updates and rollout decisions. SIGTERM also requests a clean
stop. A hard kill or power failure can lose work since the last save.

The CLI writes `latest.pt` atomically every 100 updates or 300 seconds,
at epoch boundaries, after completed DAgger episodes and on clean exit.
Use `--save-every 50 --save-seconds 120 --log-every 5` to adjust the cadence.
A run without `-o` gets a timestamped folder under `data/agent/`. You can
also specify a checkpoint filename directly, such as `-o data/agent/bc.pt`.

Stats go to the terminal and an adjacent `.metrics.jsonl` log. Loss is the
current epoch's mean joint negative log probability. Accuracy counts a match
only if the greedy action type and every argument agree with the label. Both
are training metrics computed before the update, excluding padding. Gradient
norm is measured before clipping. Throughput counts supervised decisions per
second during this invocation, including collection and checkpoint time.

Resume restores the policy, optimizer, GRU memory, shuffle position, counters
and dataset manifest. Keep the same episode files in place. Their hashes are
checked on resume. To extend a BC run, set a larger **total** epoch target
with `--resume data/agent/run1 --epochs 30`. To change datasets or training
settings, start a new run with `--init data/agent/run1` to reuse weights only.

The default device selection tries CUDA, then MPS, then CPU. Override it with
`--device cpu`, `--device mps`, or `--device cuda`. Batch size counts episodes.
The trainer shuffles whole episodes and detaches recurrent state after each
chunk of `--steps` decisions. Defaults are `--batch-size 16 --steps 8
--activation-checkpointing`. The board Transformer recomputes its layers during
backpropagation to reduce memory. Disable with `--no-activation-checkpointing`.

These three options can change on resume. Older checkpoints adopt these defaults
on first resume unless overridden. Subsequent saves remember the chosen values.
A partially processed group finishes with its original GRU states and shorter
chunks if needed. Changing batch size or steps changes optimizer updates.

## Policy

The default PyTorch policy uses 128-wide tokens, three shared board Transformer
layers, two lobby layers, and a 256-wide GRU. Each decision consumes one Gym
observation. Keep the returned memory for the same seat and reset it to None
at the start of every game. Greedy decoding picks each branch in order.
Set `greedy=False` to sample. The type and both argument heads mask out
branches without a legal completion. Training minimizes their summed negative
log probability under the expert's path.

The compact input subset is defined by `agent.model.FIELDS`. It includes seat
summaries, slots, equipment, inventory, shop, augments, current offers, carousel,
consumables, context and the legal mask. It omits detailed quest and special
mechanic state. Two observations that differ only in omitted fields can look
identical to the policy. The action vocabulary comes from `env.game.gym.ACTIONS`.

## Ordered planning

For policy play, replace `TFTEnv` with the optional learner environment.

```python
from agent.planning import OrderedPlanningEnv
env = OrderedPlanningEnv(moves_per_unit=1, domain_randomization=False)
```

Use `--ordered-planning 1` or `--ordered-planning 2` with the DAgger CLI's
`--expert` flag. The setting persists on resume. Both the teacher and the
policy must respect the current observation's action mask. Existing BC
episodes keep their original masks. Ordinary `TFTEnv` play stays unrestricted.

Each round starts in the shop. The `end` action passes to positioning, then
items, then commits the round. Passing allows saving gold and skipping
unnecessary changes. `info['planning_stage']` identifies the current stage.
Augments, carousel and mandatory choices use the simulator's normal masks.

- Shop includes rerolls, buying, selling, XP and locking.
- Positioning counts both units in a swap, including bench swaps. Each copy
  has its own move budget. Lock, record side, each dummy, bias and instrument
  setting can each be changed once per round to prevent repeated toggles.
- Items includes crafting, equipping and consumables. If a capacity change
  leaves no legal action in the stage, selling is allowed to free space.

The simulator's overall action and episode limits still apply.

## Behavioral cloning

Use one reset-to-end sequence per file, including the decision before termination
and excluding the terminal observation. Each label is an integer Gym action ID
for the corresponding pre-action observation. Convert action dictionaries with
`env.action_id(action)`. Combat replay snapshots alone lack these decision labels.

```python
from agent.data import episode, save_episode

# observations and expert_ids come from your own demonstration loader.
save_episode("example.npz", episode(observations, expert_ids))
```

## DAgger

Once you have an importable teacher function, replace `your_module:expert`
with its module and name. Use a stateless teacher for the CLI.

```sh
python -m agent data/agent/demos --init data/agent/run1 --expert your_module:expert --betas 0.5 0.25 0 --games 2 -o data/agent/run2
python -m agent --resume data/agent/run2
```

The CLI uses the baseline environment with domain randomization disabled.
It reports learner agreement with the teacher regardless of which action was
played. If stopped during collection, it keeps every completed episode and
restarts the unfinished game from its seed on resume. During supervised
training it resumes at the next chunk. For custom environments use the Python
API below. Interactive commands and automatic checkpoints belong to the CLI.

Supply a callable `expert(obs) -> int` that can label learner-visited states
without modifying the observation or stepping the environment. If the teacher
has memory, reset it per game in the caller. Each beta is the probability of
playing the teacher's action at each decision. The learner processes every
observation and the supervised label is always the expert's choice.

Pass `--explore 0.1` with `--expert` (or `explore=0.1` in Python) to explore
on 10% of learner turns. Exploration samples a legal action type uniformly,
then a legal ID of that type. This gives rare decisions a chance alongside
the many movement targets. The default is zero. The CLI saves the probability
with the run and uses the same exploration seed on restart.

```python
from pathlib import Path
from agent.dagger import dagger
from agent.train import restore, save_checkpoint
from env.game.gym import TFTEnv

model, optimizer = restore("bc.pt")
env = TFTEnv(domain_randomization=False)
history = dagger(env, model, optimizer, expert, initial=[Path("example.npz")],
                 output="data/agent/run1", betas=[0.5, 0.25, 0.0], games=2)
save_checkpoint("dagger.pt", model, optimizer)
```

Each round saves labels and executed actions separately, then trains on the
original demonstrations and every episode collected so far. Use a fresh output
folder for a new invocation and pass prior files in `initial` to retain them.
No expert, demonstration corpus, RL objectives or simulator changes are included.

## Full action and augment coverage

Run the exhaustive check without writing demonstrations, or generate a new
directory of one-decision exercises for the existing trainer.

```sh
python agent/data/gen/full_strategy.py --check --include-special
python agent/data/gen/full_strategy.py --output agent/data/bc/full --include-special
python -m agent agent/data/bc/full -o agent/checkpoints/full
```

Each example uses a pre-action Gym mask, executes the label in the match
engine and checks shared-pool conservation. The top directory covers 3,143
Gym IDs across 18 types and 363 solo picks. Use a different `--seed` and a new
directory for another set of boards. These exercises deliberately oversample
rare targets and moves. Mix them with strategic demonstrations for BC.

The optional `special/` subdirectory contains the other 21 catalog IDs. These
are injected choices for testing representation and selection, including
partner, received-only and unavailable entries. They do not establish that
their effects are supported. Solo matches retain their normal offer rules.
To train on all 384 IDs, pass both `agent/data/bc/full` and
`agent/data/bc/full/special` as input directories in the same command.

## Solo demonstration generators

Run from the repository root. Start small to check the generated episodes.

```sh
python agent/data/gen/item_strategy.py --boards 100
python agent/data/gen/pos_strategy.py --boards 100
python agent/data/gen/augment_strategy.py --boards 100
python agent/data/gen/carousel_strategy.py --boards 100
python agent/data/gen/economy_strategy.py --boards 100
python -m agent agent/data/bc/items agent/data/bc/positions agent/data/bc/augments agent/data/bc/carousel agent/data/bc/economy -o agent/checkpoints/bc --batch-size 16 --steps 8 --epochs 5
```

The teachers use synthetic solo scenarios and heuristic choices. Prior picks
use the match's eligibility and tier rules on the sampled lineup. Selection
grants and pending choices are resolved, but earlier fights are not replayed.
Regenerate data in fresh directories to use the wider distribution. Economy
episodes include purchases, sales, XP, rerolls, unit moves and ending the turn.
The [optional MLX evaluator](data/gen/general/README.md) generates additional
simulator-verified tactical demonstrations. Add `agent/data/bc/general` as
another input folder once it contains episodes. Training records the input
file list at startup. Use a new output and `--init agent/checkpoints/bc` to
include new files after a run. Generated episodes and checkpoints stay local.
