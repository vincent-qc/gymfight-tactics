# Offline combat repair experiments

Run from the project root with the Python version pinned by the local baseline manifest.
The command reads existing evidence, freezes the current simulator in a temporary directory
and writes a candidate diff for review. It never promotes a change, records votes or overwrites
an earlier run. The example uses historical development footage that has already influenced
combat rules. It cannot estimate unseen-game performance.

```sh
python3 -B -m training.repair data/2026-12-16/runs/audit7_verified/cases.data.json \
  --validation tv_2952394183 --method joint --seeds 0 1 2 --jobs 4 \
  --output data/runs/joint-01
```

Pass individual case files or frozen case maps. Supply only training broadcasts from
the [registry](../agents/videos.md), never a sealed test set. Verify original sources,
patches and reuploads before running. One or more broadcast IDs designate a separate
development panel. The loader checks identities, explicit split tags, known reservations,
duplicate fights, board readiness and timed equipment. Use `--timing early` and
`--timing late` on the same original inputs to check sensitivity to equip brackets.
Already timed events retain their supplied times.

## Methods

The default `joint` run uses all training fights. To narrow it, pass
`--budget N` or select fights containing a specific `--champion`. Other
champions in those fights remain eligible. Development labels stay out of selection.

1. Read the source locks and open questions. Probe one live effect per champion
   at three stars with three AD/AP profiles. Check each declared packet's response
   to AD, AP, attack speed, health, armor and MR separately. A formula mismatch
   needs investigation against the export. Never fit published amounts to a fight.
2. Test each eligible champion's local first effect and speed timing, then all
   registered local mechanics, even after a timing gain. These include damage
   and scaling behavior, projectile travel, spell targeting, collision, movement,
   healing, shields, interruptibility and effect order. See [hypotheses.py](hypotheses.py)
   and [additional.py](additional.py) for the exact bounds and alternatives.
3. Combine the best improving choice per parameter. Compare that combination
   to the best single change. Try replacing or removing each local choice until
   no single change improves the result. An explicit `--rounds` caps these passes.
4. Compare shared movement, damage, proc, equipment and summon hypotheses on
   the original simulator and the local finalist. These trials cannot vote,
   alter the local winner or enter its patch. Before changing a shared rule,
   require independent observations from at least two distinct champions
   supporting the same prediction under the [review rules](../../env/agents/rules.md).
5. Replay finalists against the separate development broadcast. Under the default
   ending objective, prioritize exact living boards, then exact survivor sets, then
   lower ending loss, then fewer edits. A tie with the original leaves it unchanged.

`--jobs` controls the number of isolated workers. Each worker restores all files
between candidates. Reuse a completed batch from an interrupted run with
`--resume-from data/runs/joint-01 --output data/runs/joint-02`. The cache key
covers the simulator, scoring and training code, seeds, cases and candidate.
Only run on trusted local data. Resumed simulations are counted separately.

This is a bounded search. A source conflict, missing board history or a question
without a testable alternative stays unresolved. Add a bounded comparison and
a test for each newly identified estimate. A tie or a round limit cannot
establish that a global change is necessary or impossible.

| `--method` | Search |
| --- | --- |
| joint (default) | Local timing and mechanics, combinations, shared diagnostics and formula checks |
| local | Bounded first-effect delay for one champion |
| frozen | Current checkout with no edits |
| numerical | Bounded coordinate search on chase delay and movement step duration |
| structural | Beam search over chase formulas and shuffled or prioritized action order |
| gsim | Calibrate the current structure and each new structural candidate separately |
| full | Same joint search with disagreement-based selection of training fights |

All methods except `full` draw a reproducible random subset using `--selection-seed`.
All methods replay the same paired seeds within a run. The full method first forecasts
two seconds from initial configurations under three competing movement models. It ranks
fights by mean per-actor Jensen-Shannon divergence of the predicted position and survival
distributions. This screen omits future equipment events and labels. The archived inputs
are already annotated and checked for eligibility. This is a retrospective selection
experiment, not evidence that annotation costs actually fell. Screening is skipped
when the budget covers the entire pool.

The [G-Sim](https://proceedings.mlr.press/v267/holt25b.html) adaptation alternates
structure proposals and bounded gradient-free calibration. Increase `--polls` to refine
timings around each structure's best point. A poll tests both directions of both
coordinates and halves the step for the next poll. The search always retains the
unmodified baseline as a competitor. Set `--rounds`, `--width` (new proposals per round)
and `--beam` (surviving structures). Use at least three rounds to explore combinations
when the first two rounds cover only individual changes.

The built-in proposer uses first observed errors to prioritize movement versus
initiative alternatives. It runs locally without model calls. Following
[PatchWorld](https://arxiv.org/abs/2605.30880), feedback includes counterexamples and
paired regressions. The first observed mismatch can occur well after the causal event.
The beam approximates competing-hypothesis search from
[GIF-MCTS](https://arxiv.org/abs/2405.15383) and
[ModelSMC](https://arxiv.org/abs/2602.18266). It does not estimate a Bayesian posterior
or run a Monte Carlo tree. The active selector adapts
[query by committee](https://proceedings.neurips.cc/paper/1992/file/3871bd64012152bfb53fdf04b401193f-Paper.pdf).

## Optional agent and history

Pass `--agent /absolute/path/to/trusted-executable` to have a local adapter propose
structures each round. The adapter runs with your normal permissions. Use one that
keeps training evidence private. It receives the grammar, parents and training feedback
as JSON on stdin and must return JSON on stdout. See `prompt-0.data.json` in a structural
run for an example input. A response can look like this.

```json
{
  "proposals": [
    {
      "model": {"chase":"range","order":"short_first","delay":0.25,"step":0.25},
      "reason": "Test whether short-range units occupy contested hexes before ranged units chase."
    }
  ]
}
```

Include integer `input_tokens` and `output_tokens` when known. Omitted counts are
reported as unknown for agent runs. Structural-only comparisons force both timings to baseline.
Responses select bounded templates in [models.py](models.py). Free-form Python
patches are not executed. The grammar covers opening ranged chase, ordinary movement
cadence and simultaneous action order. It leaves attack reach, source stats, ability
timings and observation geometry unchanged. Add new reviewed templates and focused
tests to extend the space.

For a growing panel, pass `--prior data/runs/movement-01` to seed the next search
with the strongest distinct training hypotheses. The old training cases must all
be selected unchanged, and the simulator fingerprint must match. The new run replays
the hypotheses on the complete selection. Use nested budgets and the same acquisition
settings. Prior validation results are never loaded. Include earlier compute costs
when comparing cumulative efficiency.

## Reading results

Joint runs include the following additional files.

- `inventory.data.json` lists locks, historical uncertainties, applicable alternatives
  and packet sensitivities. Older narrative notes may have been superseded.
- `scaling.data.json` contains the isolated formula probes. Synthetic stat profiles
  belong only to the probe and never change the simulator's source data.
- `trials.data.json` gives each single change, scope, scores and fights with changed
  ending metrics. An unchanged score can hide an untriggered mechanic.
- `progress.data.json` records each search phase. `shared.data.json` contains the
  best comparison with shared trials included. A local model can still win.
- Check `untested_open_rules`, `unresolved_formulas`, `local_stop` and `remaining`
  in the report before interpreting a result. Counts refer to the registered
  grid. Continuous values, unseen states and all pairwise interactions remain open.

All methods save the following files.

- `report.data.json` records selected fights, scores, hashes and simulation counts.
  Compare `training` and `validation`. Validation occurs only after the choice is fixed.
- `ledger.data.json` retains every evaluated model, per-fight scores, first mismatches,
  winners by seed and changes relative to baseline. Negative loss differences are better.
- `calls.data.json` records executed batches, excluding cache hits. Separate opening runs from full simulations. Costs differ across methods.
- `validation.data.json` preserves individual improvements and regressions.
  `candidate.patch` is empty if the baseline wins. Follow the independent
  [review workflow](../../.agents/skills/tft-update-core/SKILL.md) before adoption.

The optional `distribution` objective averages post-start observed fields within each
fight, then weights fights equally. It combines categorical Brier scores for position,
half multiclass Brier for survival, and empirical CRPS for exact HP, shield, mana and
counts using comparator scales. Other fields, intervals and missing numeric predictions
retain the existing losses. This hybrid is not a joint likelihood. Null labels are
ignored. Winner accuracy and multiclass winner Brier are separate diagnostics for
unambiguous terminal observations. Use `--objective loss` to optimize the original
comparator. Keep the number of seeds fixed for comparisons and rerun finalists on
fresh seeds to assess Monte Carlo noise.

## Ending-board hillclimb

The default `--objective ending` compares each seed's own final state with the recorded
terminal board. This ignores elapsed time, intermediate frames and death locations.
All starting units need known terminal survival. IDs follow the case mapping,
including distinct copies. Known champion identities must agree. Extra living
actors count against the prediction. Unknown survivor positions are masked.

Loss is 40% for failing to match the whole observed living board, 25% for
failing to match the survivor set, 25% for one minus survivor Jaccard similarity,
and 10% for average survivor hex distance divided by four and capped at one.
Missing survivors with a known hex get maximum position error. Truncated simulations
receive unit loss. The weights are engineering choices. The panel has no survivor
HP labels, so HP is excluded. See `exact_board` and `exact_survivors` for joint
match rates. The scoring unit is an individual seed, averaged within each fight.
