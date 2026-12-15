# Set 19 game environment

The match layer wraps the existing combat simulator. `env.game.engine.Match` owns eight players, shared physical champion stocks, shops, inventories, progression and matchmaking. `env.gym_env.TFTEnv` exposes one learning seat with seven replaceable opponents. Encounters are disabled.

## Settled decision states

One action returns one settled decision state. Buying removes the shop offer, charges gold, places the unit on the bench and resolves all automatic merges, item returns and unlock checks before returning. A purchase that cannot settle is rejected without charging gold. Moving, equipping, using consumables and selecting augments likewise resolve their automatic consequences first.

Ending planning marks the player ready. In the Gym wrapper, opponent decisions are resolved automatically; once everyone is ready, combat runs synchronously and its result, player damage, eliminations, rewards and round progression are resolved before `step` returns. There are no animation, waiting-time or individual combat-tick actions. An augment, carousel or armory choice is its own next decision. The lower-level eight-controller `Match` API can expose a ready/waiting state while another externally controlled seat still needs to act.

## Run

The existing combat-training baseline uses Python 3.9.6. A matching environment with Gymnasium 1.1.1 is installed in `experiments/.game-venv39`; dependencies are deliberately outside `env` so they do not enter the combat source fingerprint.

```sh
experiments/.game-venv39/bin/python -m env.play --mode gym --seed 7
experiments/.game-venv39/bin/python -m env.play --mode match --seed 21
```

For a fresh installation, create a virtual environment outside `env` and install `env/requirements-game.txt`. Pure combat callers do not need Gymnasium. To preserve the existing frozen trainer baseline, use its recorded interpreter version; changing interpreters changes that baseline fingerprint.

```python
from env.gym_env import TFTEnv

environment = TFTEnv(snapshot_interval=5.0)
observation, info = environment.reset(seed=7)
action = environment.action_id({'type': 'buy', 'index': 0})
if environment.action_masks()[action]:
    observation, reward, terminated, truncated, info = environment.step(action)

# Ending planning simulates the fight and advances to the next decision.
observation, reward, terminated, truncated, info = environment.step(
    environment.action_id({'type': 'end'})
)
replays = environment.combat_replays()
```

Importing `env.gym_env` also registers `tft-set19-v0` with Gymnasium. `env.play` demonstrates a complete executable policy; it is a baseline opponent, not a trained agent.

## Actions, observations and reproducibility

`ACTIONS` in `env/gym_env.py` defines the stable integer-to-action mapping. Actions cover buying, selling, positioning and swapping, rerolling or locking the shop, buying XP, item equipment and combination, consumables, augment selection and rerolls, item/trait cashout choices, carousel selection, Bias assignment, instruments, dummies and True Damage record sides. Slots 0–27 are the four-by-seven board in row-major order; 28–36 are the nine bench slots. Item inventory indexes are separate.

`action_masks()` supplies legal actions for MaskablePPO or another masked policy. An invalid masked action gives -0.01 and leaves gameplay state unchanged. A valid action has zero reward until terminal placement, which gives `(4.5 - placement) / 3.5`. Step budgets truncate separately from actual player elimination. A configurable planning-action limit ends a legally settled turn, preventing endless shop-lock loops.

The numeric observation includes public boards, stars, equipped items, champion persistent counters, health, levels and augments; the learning seat also sees its shop, inventory, choices, unlocks, progress, special positions and tracked augment state. Opponent shops and private currency are hidden. Feature orders are defined by `CHAMPION_STATE_KEYS`, `PROGRESS_KEYS`, catalog indexes and the assignments in `observe`. Debug information in `info['state']` includes a richer snapshot and the seed; do not use that debug seed as a policy input. Some rare augment bookkeeping is richer in this debug snapshot than in the fixed numeric representation, so the environment does not claim a fully observed Markov state for every unusual augment.

Seeds reproduce market, rewards, matchmaking and combat randomness. `get_state()` / `set_state()` clone the game and random generator states for paired comparisons. `Match` allows all eight seats to be controlled directly; the Gym wrapper accepts per-seat opponent callbacks through `opponents`, each receiving an observation and action mask.

`combat_replays()` retains the last round's complete combat outputs. `snapshot_interval` is configurable (1, 2, 5 or another positive number), while event traces remain available. Combat trajectories use the same existing simulator and can still be tested or calibrated independently with the combat/training entry points. Persistent ownership is separate from transient combat actors: losing a fight does not delete owned champions or equipment. Physical copies reserved in shops, special shops and carousels are included in the pool conservation audit.

## Source facts and remaining approximations

The target is Set 19, patch 19.1c, including the December 8 official corrections where available. This is an executable research environment, not a verified replica of the Riot client. The coverage inventories distinguish published constants, source conflicts and implemented approximations; passing tests establishes software behavior rather than real-game parity.

- `env/game/rules.json`: economy, XP, pool sizes, shop odds, augment rounds/patterns and player damage. `env/game/sources/manifest.json` pins downloaded evidence with hashes. Some general game rules are inherited rules rather than a Set 19-specific Riot engine specification.
- `env/game/loot_tables.json`: published Hyperpop rewards, True Damage cashout rows and Collab variations. Regenerate with `python -m env.game.import_tables`. Experimental Collab variations are excluded from normal selection.
- `env/augment_coverage.json`: all 122 combat augment reviews, their exact supported facts, conflicts and remaining runtime questions. Source-confirmed does not mean every timing or interaction has been demonstrated against footage.
- `env/game/coverage.json`: game-layer omissions and approximations. Of 383 exported augment records, 365 are executable normal-game offers; ten Double Up records and seven received-only Pyramid variants are excluded, and Family Heirlooms is excluded because its base-game item-trading prerequisite was not verified. Executable does not mean every loot distribution or rare quest is exact.

Important approximations include PvE creature stats and normal loot weights; carousel movement and cost mixtures; exact matchmaking and ghost scheduling; unlock sampling weight decay; rare augment reward tables, stat booster amounts and quest conditions; and some inherited combat timing/geometry details. Logs mark several approximate reward routes with `approximate_*` events; the coverage inventory is the comprehensive list, since not every approximate operation has an individual log marker. Instrument placement currently behaves as a board overlay rather than a separately reserved unit hex. Encounters and real-time user-interface timing are intentionally not modeled.

## Checks

`env/test_game.py` covers settled purchases and merges, rejection without mutation, physical pool conservation, unlocks, item and augment choices, trait economies, persistent combat rewards, Gymnasium's API checker, deterministic restoration and synchronous combat advancement. Existing combat and trainer regressions run separately alongside it. Full episodes in `env/game/verification.json` are smoke checks with baseline opponents; no RL training or real-client validation is claimed.

```sh
PYTHONDONTWRITEBYTECODE=1 experiments/.game-venv39/bin/python -m unittest \
  env.test_augments env.test_hero_augments env.test_game \
  env.test_combat env.test_overtime env.test_arrangement env.test_constraints \
  env.test_formulas env.test_official env.test_timing env.test_set19_reference \
  env.test_train
```

The existing trainer's process memory monitor needs permission to read process usage. A sandbox blocking `ps` makes that monitor fail closed; it is not a reason to disable the memory guard.
