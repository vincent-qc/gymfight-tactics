# Local matchup estimates

From the repository root, run one local fight 200 times on seeds 0 through 199. No external service is involved.

```sh
python3 -B -m training.monte_carlo - --stage 2 --no-domain-randomization <<'JSON'
{"boards":[[{"champion":"Olaf","position":[0,3]}],[{"champion":"Taric","position":[0,4]},{"champion":"Taric","position":[0,3]}]]}
JSON
```

For a batch, put an array of case objects in a JSON file. Each case uses the same seed range. Output follows the input shape and order.

```sh
python3 -B -m training.monte_carlo cases.json --seed 50 --iterations 30 --domain-randomization --output results.data.json
```

Each case needs `boards` in the local combat format. Optional fields are `name`, `stage` (default 2), `domain_randomization` (default false), `dt` (0.05), `max_time` (45), `traits` (true), `augments` and `item_events`. Command-line stage and randomization flags override case values. Keep original unit order to reproduce actor IDs and deterministic ties.

- Outcomes are from team zero's perspective. The raw win rate counts a draw as a non-win. The separate half-draw score awards half a point per draw.
- The 95% Wilson interval describes uncertainty in the raw simulated win probability under independent samples. It does not measure simulator accuracy. Duration is in seconds with sample standard deviation.
- Survivor sets count all surviving actor IDs. First attack targets count the first resolved basic attack per starting unit. An initial lock or canceled windup does not count. Units without an attack receive `no_attack`.
- Truncated fights appear in counts only. All other estimates exclude them. Undefined estimates are null. The normal combat timeout counts as a completed outcome under the engine's rules.
- The replay fingerprint covers the model, boards, settings and ordered seeded results including event logs and snapshots. A model change within a case aborts the run. Retain the input and simulator version for reproduction.

## Sampling uncertain mechanics

Pass a sparse `priors` mapping and enable domain randomization. The same mapping works in
`Combat`, `simulate`, `Match`, `TFTEnv`, and `raw_env`. Each draw is shared across both
teams for one combat. An explicit hero ability supplied in the board history takes
precedence. The model manifest includes the prior and the replay records the draws.

```python
from env.combat import domain
from env.combat.distributions import beta, particles, update
from training.monte_carlo import run_case

amumu = "DA_Amumu19"
defaults = domain.catalog()
assert defaults[amumu]["recovery_fraction"] == beta(mean=.5, std=0.)

# Illustrative prior. Twenty percent at each endpoint, the rest centered at 0.5.
recovery = beta(mean=.5, std=.2, p0=.2, p1=.2)
case = {
    "boards": [[{"champion": amumu, "position": [0, 3]}],
               [{"champion": "Sett", "position": [0, 3]}]],
    "domain_randomization": True,
    "priors": {amumu: {"recovery_fraction": recovery}},
}
report = run_case(case, iterations=200)
```

Recovery runs from attack launch (0) to normal action unlock (1). A value of 0.5
allows casting halfway between those events. Movement and the next attack keep
their existing clocks. Use either per-champion recovery or a global experimental
attack lock in a combat.

Each mechanic keeps its family when uncertainty is zero. A deterministic
distribution returns its exact value without consuming a random draw.

| Family | Use | Deterministic setting |
|---|---|---|
| `beta(mean, std, low=0, high=1, p0=0, p1=0)` | Recovery, attack launch and unlock, probabilities | `std=0` with no endpoint mixture |
| `lognormal(median, sigma)` | Cast and mana lock durations, stat and damage scales | `sigma=0` |
| `uniform(low, high)` | First-effect windows and cast curve exponents | Equal bounds |
| `categorical(values, weights)` | Target counts, tie policy, finite hypotheses | One nonzero weight |

For Beta priors, mean and standard deviation describe the continuous component in
the units of the interval. The optional weights `p0` and `p1` add exact outcomes
at the lower and upper bounds. Positive variance requires an interior mean and
`std² < (mean - low) (high - mean)`. When reopening a boundary value, first move
the mean inside the interval. A zero log-normal median requires zero log-space
sigma. Deliberately broaden a deterministic prior before updating it with data.
A reweighted grid cannot add new values to its support.

To reopen just one phase, copy its catalog entry and change the spread, e.g.
`dict(defaults[amumu]["attack_launch_fraction"], std=.04)`. This preserves the
other phase's bound. Independent launch and unlock distributions must never
overlap out of order. Movement uses `step_seconds` per hex before speed bonuses
and `ranged_chase_seconds` for the opening ranged movement gate. The sampled
`base_radius_hex` scales with star level for attack reach and projectile collision.
`ranged_reach_bonus_hex` adds 0.1 hex to ranged attacks alone. The opening
delay applies when an enemy starts within `opening_approach_hex` (one hex)
of attack reach. Each copy checks its own starting tile.
An explicit targeting radius in kernel state takes precedence.

Use `domain.catalog()[id]` for field names. Champion timing, `target_tie` (seeded or stable), `stats.*`, combat
augment `params.*`, and hero `ability.*` accept experimental values. List indexes
start at zero. Champion `source.*`, `cast.*`, `passive.*`, and `by_star.*` entries
document pinned coefficients and are read-only. The catalog covers structured
numeric fields. Hard-coded behavior in individual hooks is outside its scope.

For an evidence update, use `grid = particles(recovery, 128, seed=7)`. Evaluate
each `r` in `grid["values"]` using `beta(mean=r, std=0)` and matched simulation seeds. Estimate
the likelihood of the observed event window under each hypothesis, accounting
for measurement uncertainty. Replace the prior with `update(grid, likelihoods)`
and save the resulting JSON in the next case. Count one observed fight once,
even if simulated hundreds of times. No observations are inferred automatically.

## Reproducing the input-order comparison

Use the example above with 200 seeds starting at zero. Run it again with the two defenders listed in reverse order, preserving each unit’s position. Repeat both orderings with domain randomization enabled. For the asymmetric comparison, replace the Taric at [0, 3] with Braum and repeat all four conditions. Compare mean durations and track the defender at [0, 4] by position, since reversing the list also changes its actor ID. This is a sensitivity check, not an estimate of live-game accuracy.

## Paired team checks

`python -B -m training.matchups | python -B -m training.monte_carlo - --iterations 3`
runs 28 pairings of synthetic level-eight teams with two placements and both
side assignments (336 fights). Each team uses four frontline units, a two-item
tank and a three-item backline carry. Stars are fixed at two to isolate team
and placement changes. These boards do not model shop availability or observed
play rates. Compare adjacent results by complementing the second half-draw
score to keep the same team in view. Repeat large differences with more seeds
before investigating turn order. Three seeds only screen for failures.

Use `--size 4` through `--size 9` on training.matchups to vary the number
of units. Boards progress from stage two to five with different item budgets
and star levels. Levels five through seven build on the same eight cores.
The default is eight. Passing stage only to the Monte Carlo runner changes
combat scaling but keeps the input boards unchanged.

## Equipment and augment regressions

Run `python -B -m unittest env.tests.test_loadouts` for 568 additional
matchups and a coverage check. Each scenario uses seed 31000 plus its
zero-based index. To isolate the first case, run
`python -B -m unittest env.tests.test_loadouts.LoadoutTests.test_loadout_000`.
For independent seed sweeps, pipe `python -B -m training.loadouts` into
`python -B -m training.monte_carlo - --iterations 3`.

The generator varies equipment and augments between side assignments.
Use the original paired cases for side comparisons. All 33 artifacts and
seven hero augments appear. The suite checks starting equipment, selected
bonuses, combat completion, and health, shield and occupancy constraints
at one-second snapshots. Inclusion alone does not validate effect timing
or agreement with real fights.
