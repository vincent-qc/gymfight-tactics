# Solo TFT combat evaluator and BC generator

Run from the repository root with the local rule catalogs and an Apple silicon
Mac with Metal available. The existing tft Conda environment has MLX installed.
For a fresh environment install both agent/requirements.txt and
agent/data/gen/general/requirements.txt.

```sh
conda activate tft
python agent/data/gen/general/train.py
python agent/data/gen/general/generate.py --boards 100
```

The first command trains a **combat evaluator**. The second makes legal BC
demonstrations in `agent/data/bc/general/`. To train the separate player policy
on those demonstrations, include that directory in the existing BC command
alongside other labeled episodes. These short sequences only teach item
decisions, positioning and bench substitutions.

## Training

Eight spawned CPU workers run unchanged combat rules and the main process
trains three independent MLX Transformer models on the GPU. Each sample pair
uses the same initial board, opponent and combat seed for the unchanged and
modified lineup. The model sees champion IDs, local hexes, stars, equipment,
augments, stage, level and gold. Its five outputs estimate win score (draws
count half), each side's survivor count and each side's remaining HP. It does
not observe every simulator variable. Solo scenario sampling excludes partner
and other Double Up mechanics. This does not filter older files on disk.

Rerun the same training command to continue from the latest completed weights.
The first continuation reads the original round checkpoints and all 2,500
training pairs without modifying them. Older single-seed pairs receive one
third weight in the ranking term. A fresh run starts with 2,000 initial pairs.
Each invocation adds one active round by default, with 2,500 new pairs up to
25,000 total. After that, training continues on the accumulated labels.
Use `--rounds 0` for a fit without additional screening, or `--rounds 9` to grow
from 2,500 to 25,000 in one invocation. Change the ceiling with `--target-pairs`.

Each new pair uses three shared combat seeds. The fixed validation panel has
2,000 pairs. The first continuation therefore needs 27,000 fights, then
15,000 per full additional round. Screening prioritizes disagreement and close
comparisons from a 5x pool, keeping 20% random. Training includes buying and
fielding a unit, selling and replacing one, and leveling to field an extra unit.
These compare immediate combat strength only. The BC generator keeps its
original tactical action types to avoid teaching spending without future value.

The loss adds Bradley–Terry ranking weighted by margin and seed agreement to
win and survivor/HP prediction. Each round runs up to 20 epochs with patience
4, using validation rank accuracy and breaking ties by lower win MSE.
`--batch` counts pairs. New files live under `agent/data/evaluator/ranking/`.
Rerunning after interruption restores completed 128-pair blocks and the latest
completed epoch including AdamW state. Each new round starts a fresh optimizer
with the latest weights. Keep seed, validation size, combat repeats, ensemble
size, simulator and catalogs fixed or use a different `--run`.

Inspect validation win MSE, survivor and HP mean absolute errors, and especially
`rank_accuracy` on `ranked_pairs` where the utility difference exceeds 0.001.
These are synthetic development metrics, not evidence of real game accuracy.

## Generating demonstrations

```sh
python agent/data/gen/general/generate.py --kind positions --boards 500 --workers 8 --seed 5000
```

Use `--kind items`, `positions`, `board` or `mixed` (default). The default
checkpoint is `ranking/best.safetensors` when available, otherwise the latest legacy round. Use `--model` to
select a specific ensemble. The learner scores up to 64 candidate plans per
board against two opponents. The simulator rechecks the top three and unchanged
board against both opponents using two paired seeds, up to 16 fights per
attempt. Utility is win score plus small bounded survivor and HP margins.
Only improvements over `--margin` are saved. Ties and worse candidates produce
no label. The chosen plan covers one item (possibly combining first) or one
move. This does not exhaustively optimize a whole board or choose whether to
end planning.

`--boards` counts attempts. Repeating a seed skips existing accepted files but
retries rejected boards. Advance `--seed` by the previous attempt count for
new boards. Use a separate `--output` when comparing checkpoints or settings.
Training/validation use disjoint even scenario IDs, generation uses odd IDs.
Use `python agent/data/gen/general/test_general.py` for CPU harness checks.
