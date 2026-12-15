# Set 19 game environment

The match layer wraps the existing combat simulator. `env.game.engine.Match` owns eight players, shared physical champion stocks, shops, inventories, progression and matchmaking. `env.game.gym.TFTEnv` exposes one learning seat with seven replaceable opponents. Encounters are disabled.

## Settled decision states

One action returns one settled decision state. Buying removes the shop offer, charges gold, places the unit on the bench and resolves all automatic merges, item returns and unlock checks before returning. A purchase that cannot settle is rejected without charging gold. Moving, equipping, using consumables and selecting augments likewise resolve their automatic consequences first.

Ending planning marks the player ready. In the Gym wrapper, opponent decisions are resolved automatically; once everyone is ready, combat runs synchronously and its result, player damage, eliminations, rewards and round progression are resolved before `step` returns. There are no animation, waiting-time or individual combat-tick actions. An augment, carousel or armory choice is its own next decision. Carousel choices directly select one champion; no walking, pathfinding or release-timer actions exist. Source-backed rarity layouts can contain9,11or13champions; identities are uniform among available non-unlockable champions of each required cost, independent of shop odds or any player’s unlocks. The lower-level eight-controller `Match` API can expose a ready/waiting state while another externally controlled seat still needs to act.

## Run

The Gymnasium and PettingZoo wrappers require the packages declared in `env/game/requirements.txt`. Install them in your Python environment. The combat and match engines use the standard library.

```sh
python3 -m env.cli.play --mode gym --seed 7
python3 -m env.cli.play --mode match --seed 21
python3 -m env.cli.play --mode aec --seed 7
```

For a fresh installation, run `python3 -m pip install -r env/game/requirements.txt` in your chosen Python environment. Pure combat callers do not need Gymnasium. To preserve the existing frozen trainer baseline, use its recorded interpreter version; changing interpreters changes that baseline fingerprint.

```python
from env.game.gym import TFTEnv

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

Importing `env.game.gym` also registers `tft-set19-v0` with Gymnasium. `env.cli.play` demonstrates a complete executable policy; it is a baseline opponent, not a trained agent.

## Actions, observations and reproducibility

`ACTIONS` in `env/game/gym.py` defines the integer-to-action mapping; new consumable actions are appended to its existing sequence. Actions cover buying, selling, positioning and swapping, rerolling or locking the shop, buying XP, item equipment and combination, consumables, augment selection and rerolls, item/trait cashout choices, carousel selection, Bias assignment, instruments, dummies and True Damage record sides. Slots 0–27 are the four-by-seven board in row-major order; 28–36 are the nine bench slots. Item inventory indexes are separate.

`action_masks()` supplies legal actions for MaskablePPO or another masked policy. An invalid masked action gives -0.01 and leaves gameplay state unchanged. A valid action has zero reward until terminal placement, which gives `(4.5 - placement) / 3.5`. Step budgets truncate separately from actual player elimination. A configurable planning-action limit ends a legally settled turn, preventing endless shop-lock loops.

The numeric observation includes public boards, stars, equipped items, champion persistent counters, health, levels and augments; the learning seat also sees its shop, inventory, choices, unlocks, progress, special positions, full Cheat Codes, quest metrics, signatures, max Tactician HP and tracked augment state. Opponent shops and private currency are hidden. Feature orders are defined by `CHAMPION_STATE_KEYS`, `PROGRESS_KEYS`, catalog indexes and the assignments in `observe`. Debug information in `info['state']` includes a richer snapshot and the seed; do not use that debug seed as a policy input. Observation schema 2 additionally supplies booster pools, component bags, per-unit augment counters, code action histories, unlock weights, rerolled augment slots, recent real opponents, ghost counts, carousel pick order and remaining decision budgets. The supplementary numeric mechanics tree preserves the viewer's entire private Player state (including pending reward schedules, all queued choices, overflow and nested mechanics) plus public opponent boards, public placements and fight histories. Thus new nested fields do not silently disappear. This is deliberately a player-view POMDP: other players' private fields, random seeds, actual pool reservations and pre-sampled future loot/augment schedules are excluded.

Seeds reproduce market, rewards, matchmaking and combat randomness. `get_state()` / `set_state()` clone the game and random generator states for paired comparisons. `Match` allows all eight seats to be controlled directly; the Gym wrapper accepts per-seat opponent callbacks through `opponents`, each receiving an observation and action mask.

`combat_replays()` retains the last round's complete combat outputs. `snapshot_interval` is configurable (1, 2, 5 or another positive number), while event traces remain available. Combat trajectories use the same existing simulator and can still be tested or calibrated independently with the combat/training entry points. Persistent ownership is separate from transient combat actors: losing a fight does not delete owned champions or equipment. Physical copies reserved in shops, special shops and carousels are included in the pool conservation audit.

## Source facts and remaining approximations

The target is Set 19, patch 19.1c, including the December 8 official corrections where available. This is an executable research environment, not a verified replica of the Riot client. The coverage inventories distinguish published constants, source conflicts and implemented approximations; passing tests establishes software behavior rather than real-game parity.

- `data/rules/game/rules.data.json`: economy, XP, pool sizes, shop odds, augment rounds/patterns and player damage. `data/rules/game/sources/manifest.data.json` pins downloaded evidence with hashes. Some general game rules are inherited rules rather than a Set 19-specific Riot engine specification.
- `data/rules/game/loot_tables.data.json`: published Hyperpop rewards, True Damage cashout rows and Collab variations. Regenerate with `python -m env.game.import_tables`. Experimental Collab variations are excluded from normal selection.
- `data/rules/game/research_tables.data.json`: imported PvE/orb/egg/pack tables, regenerated with `python -m env.game.import_research`; `rule_facts.data.json` holds source-backed booster, code and quest constants. `research_review.data.json` records26reviewed fact groups, conflicts and remaining unknowns, with pinned evidence in `game/sources/research/manifest.data.json`.
- `data/rules/agents/augments.data.json`: all 122 combat augment reviews, their exact supported facts, conflicts and remaining runtime questions. Source-confirmed does not mean every timing or interaction has been demonstrated against footage.
- `env/game/coverage.data.json`: game-layer omissions and approximations. Of 383 exported augment records, 365 are executable normal-game offers; ten Double Up records and seven received-only Pyramid variants are excluded, and Family Heirlooms is excluded because its base-game item-trading prerequisite was not verified. Executable does not mean every loot distribution or rare quest is exact.

PvE now samples a lobby-wide quality plan with weighted, stage-specific orb contents, per-player component bags and published component-total bounds; Raptors include a component anvil, and epic monsters pay at HP thresholds. The stage1 starter component is credited against that stage's total. The exact joint sampler and within-round drop allocation remain implementation choices. Monster stat templates remain approximate because historical wiki values were not established for Set19.

Golden Egg, Booster Packs/Box, Trait Ladder, Expedition and Warpath use published reward bundles; Booster Box preserves explicit star levels. Six stat boosters replace the old five guessed values, and Masterwork/lucky-chest rewards have usable actions. Cheat Codes use actual stage sequences, and quests count eligible Heartsteel damage/healing, Lightbringer kills and distinct fansign signatures. Normal Magic Roll outcomes are mapped; Loaded Dice bias and secret-egg delivery details remain explicit gaps.

Current sources disagree on several individual rewards and odds. `research_review.data.json` keeps those conflicts, chosen values and patch evidence. The target stays19.1c; newer19.2values are not silently imported. Matchmaking uses the accepted approximation below. Exact unlock weight decay, some rare reward routes and inherited combat timing/geometry remain unverified. Carousel walking and real-time releases are intentionally abstracted into direct HP-ordered picks; the source table’s internal CompletedUnbuilt filtering remains uncertain. Instrument placement remains an overlay. The20slot item capacity is confirmed, while rare overflow/instrument edge cases are accepted approximations; nested observation state is now covered. Logs mark approximate routes with `approximate_*`; the review inventory lists gaps that do not emit an individual marker.

## Checks

`env/tests/test_carousel.py` checks weighted source layouts, all13slots, uniform eligibility, pool conservation and item return; `env/tests/test_game_research.py` additionally checks sourced loot, component bounds, consumables, long codes and quest eligibility; `env/tests/test_game.py` covers settled purchases and merges, rejection without mutation, physical pool conservation, unlocks, item and augment choices, trait economies, persistent combat rewards, Gymnasium's API checker, deterministic restoration and synchronous combat advancement. Existing combat and trainer regressions run separately alongside it. Full episodes in `env/game/verification.data.json` are smoke checks with baseline opponents; no RL training or real-client validation is claimed.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest \
  env.tests.test_game_interface env.tests.test_carousel env.tests.test_game_research env.tests.test_augments env.tests.test_hero_augments env.tests.test_game \
  env.tests.test_combat env.tests.test_overtime env.tests.test_arrangement env.tests.test_constraints \
  env.tests.test_formulas env.tests.test_official env.tests.test_timing env.tests.test_set19_reference \
  env.tests.test_train
```

The existing trainer's process memory monitor needs permission to read process usage. A sandbox blocking `ps` makes that monitor fail closed; it is not a reason to disable the memory guard.

## Matchmaking policy

`env/game/matchmaking.py` implements the agreed training approximation, not a claim
of an officially published client algorithm. With8/7/6/5living players, exclude
the last4/3/2/1real opponents. Enumerate global pairings before relaxing exclusions
from oldest to newest; emit `matchmaking_relaxed` when a complete valid pairing
requires a shorter window. Select uniformly among remaining candidate schedules,
prioritizing the fewest ghost assignments for odd lobbies. Never assign a ghost
to the same recipient twice consecutively. Ghosts do not enter real-opponent
history, and the donor alternates where possible. The donor is a pre-combat copy;
the extra fight does not apply an outcome to its real owner.

Four-player lobbies cycle through all three perfect matchings, with no repeated
pairing across cycle boundaries. Three-player lobbies rotate the ghost recipient
through all three players, and two-player lobbies duel. Eliminations rebuild the
small-lobby cycle while retaining actual opponent history. Scheduler state and
RNG are included in `get_state`/`set_state` clones. Remaining hidden cycle order
is not exposed as a policy feature.

## Complete mechanics observation

The existing engineered fields/action IDs remain available. Newly trained
policies must use the updated observation space; an old checkpoint needs its
input layer adapted. `TFTEnv.player_view(seat)` gives the reference inspectable
view. `env.game.observations.decode(obs)` reconstructs that exact view from the
numeric channels; it never reads privileged `info['state']`.

`mechanics_nodes` has columns `[parent, type, key_offset, key_length,
value_offset, value_length]`. Types0–7mean null, boolean, integer, float, string,
list, dictionary and large integer. Rows are in parent-before-child order; list
children preserve order. `mechanics_values` holds numeric leaves. Keys/string
values are UTF-8 slices into `mechanics_text`; large integers use exact decimal
text. `mechanics_lengths` gives the live node/byte counts, and unused rows/bytes
are zero. Types/padding must be masked using these lengths for a tree/sequence
policy; Gymnasium can also flatten all channels. Dictionary order is canonical,
with no unstable runtime vocabulary or hashed-key collisions.

Default capacities are8192nodes and65536text bytes, configurable through
`max_observation_nodes` and `max_observation_text`. Exceeding either raises an
explicit error rather than truncating state. Direct numeric channels cover the
common nested mechanics so ordinary policies need not infer these counters from
text keys. Private booster pools, promised rewards and unit histories belong to
the learning seat; opponent-private inventories/shops/augment bookkeeping and
pre-sampled global outcomes remain hidden. This completes represented
player-view state, not omniscience or proof of game-client equivalence.

## Eight-player self-play with PettingZoo

`env/game/pettingzoo.py` is the AEC adapter alongside `env/game/gym.py`.
Both use the same `Match` engine, action IDs, legal-action builder and player-view
observation encoder. Game rules stay in `env/game/`; combat stays in `env/combat/`;
adapter tests stay in `env/tests/test_pettingzoo.py`. No simulator is duplicated.
`env/game/requirements.txt` pins PettingZoo 1.25.0 for the existing Python 3.9
baseline and Gymnasium 1.1.1. Gymnasium's opponent callbacks remain unchanged.

```python
from env.game.pettingzoo import env

world = env()
world.reset(seed=7)
for agent in world.agent_iter():
    observation, reward, terminated, truncated, info = world.last()
    if terminated or truncated:
        action = None
    else:
        # Replace sampling with policies[agent](observation). Policies may share weights.
        action = world.action_space(agent).sample(mask=observation['action_mask'])
    world.step(action)
world.close()
```

All eight agents (`player_0` through `player_7`) are controlled externally, with
no automatic baseline opponents. Planning actions alternate over a seeded shuffled
seat order; `shuffle_seats=False` gives numeric seat order for debugging. Ready
players wait without dummy actions. Augment and armory decisions likewise come
from external policies, while carousel follows the engine's HP-ordered picks.
When the final player ends planning, combat resolves synchronously and the next
settled decision is selected. This API is sequential and intentionally not marked
parallel-convertible: purchases/merges can change the shared state immediately.

Observations are the same player-view numeric schema as Gymnasium. Only the
selected live agent has a nonzero action mask; opponent-private fields remain
hidden. A masked action costs only its actor 0.01 and does not change the game.
Each newly eliminated player receives `(4.5-placement)/3.5` once; PettingZoo
accumulates rewards until that player's next `last()`. Terminated/truncated
players must receive a final `step(None)` before removal from `agents`.

`max_steps` defaults to 24000 total live-agent actions across the match;
`max_actions_per_round` defaults to 64 per seat and forces a legal planning end.
Global budget exhaustion truncates remaining players without inventing placements
or terminal rewards. `get_state`/`set_state` preserve the match, turn scheduler,
per-seat counters, pending terminal rewards and action-sampling RNG states.
`combat_replays()` retains the existing replay path. The normal `env()` factory
adds PettingZoo bounds/order guards; `raw_env()` returns the unwrapped adapter.

`python3 -m env.cli.play --mode aec --seed 7` runs eight baseline policies through
the actual external-agent interface as an integration check; it does not train.
PettingZoo is the environment protocol. A self-play learner, opponent checkpoint
pool and policy mapping remain the responsibility of the training algorithm.
