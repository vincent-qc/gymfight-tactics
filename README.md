<p align="center">
  <img src="assets/logo.png" alt="Gymfight Tactics" width="640">
</p>

<p align="center">An experimental Teamfight Tactics Set 19 environment for reinforcement learning.</p>

<p align="center">
  <img src="https://img.shields.io/badge/TFT-19.2-E8A33D" alt="TFT version 19.2">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&amp;logoColor=white" alt="Python 3.10 or newer"></a>
  <a href="https://gymnasium.farama.org/"><img src="https://img.shields.io/badge/API-Gymnasium-0081A5" alt="Gymnasium API"></a>
  <a href="https://pettingzoo.farama.org/"><img src="https://img.shields.io/badge/API-PettingZoo%20AEC-9B59B6" alt="PettingZoo AEC API"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT license"></a>
</p>

Gymfight Tactics combines a Python combat simulator with Gymnasium and PettingZoo interfaces. Train one seat against baseline opponents, control all eight seats, or replay a fight from two starting boards.

## Combat viewer

Run `python -B visualizer/server.py` from the project root and open [Gymfight](http://127.0.0.1:8765/). Choose **Simulator** to set up the opposing boards and run a replay. **Research** explains the uncertainty model and review process.

The viewer generates a distinct emblem per unit. To use your own portraits, put PNG or WebP files named by champion ID in `visualizer/portraits/` (for example, `DA_Sett19.webp`). Reload the page to pick up changes.

## Research baseline

Runtime balance targets [Riot 19.2 through December 18](https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/). The 19.1c source assets and the frozen training baseline remain historical inputs. The runtime overlays reviewed changes. Use a fresh model fingerprint for comparisons.

- [Champion checks](CHAMPIONS.md) compare loaded stats, spell fields and timing references.
- [Mechanics checklist](MECHANICS.md) tracks every local item, trait and augment, including variants and exclusions.
- [Monte Carlo runner](training/MONTE_CARLO.md) estimates outcomes for one matchup or a batch.
- [Patch notes and outstanding validation](training/PATCH_19_2.md) explain the source choices and remaining approximations.

## Features

- **Single-agent play:** Gymnasium interface with seven baseline or replaceable opponents.
- **Multi-agent play:** PettingZoo AEC interface for eight externally controlled players.
- **Combat simulation:** hex positioning, champion abilities, items, traits, and combat augments.
- **Masked actions:** legal-action masks for purchases, positioning, equipment, and round decisions.
- **Reproducible experiments:** seeded resets and configurable combat snapshots.
- **Domain randomization:** enabled by default in both RL interfaces; disable it for controlled comparisons.
- **Video-based calibration:** compare simulated boards with timestamped gameplay observations.

This is a research simulator under active development. Implemented rules include documented approximations; matching a combat outcome does not establish client-level fidelity. See [rules and remaining gaps](env/agents/rules.md).

## Setup

Run from the repository root with Python 3.10 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install numpy gymnasium pettingzoo
```

The simulator also needs the local rule catalogs under `data/rules/`, including champion, item, augment, and game definitions. Data payloads are gitignored: a fresh checkout needs these files provisioned separately before the examples will run. There is currently no packaged `pip install gymfight-tactics` distribution.

## Gymnasium

```python
from env.game.gym import TFTEnv

game = TFTEnv(domain_randomization=True)
observation, info = game.reset(seed=42)

for _ in range(100):
    action = game.action_space.sample(mask=observation["action_mask"])
    observation, reward, terminated, truncated, info = game.step(action)
    if terminated or truncated:
        break

game.close()
```

Each step is a decision, such as buying a champion or moving a unit. Ending planning resolves combat synchronously. Observations contain the player's view of the match and an `action_mask`; combat ticks are not player actions.

## PettingZoo

```python
from env.game.pettingzoo import env

game = env(domain_randomization=True)
game.reset(seed=42)

for agent in game.agent_iter(max_iter=100):
    observation, reward, terminated, truncated, info = game.last()
    action = None
    if not (terminated or truncated):
        action = game.action_space(agent).sample(
            mask=observation["action_mask"]
        )
    game.step(action)

game.close()
```

The multi-agent interface uses AEC scheduling. It does not expose a parallel API. Both interfaces share the match engine and action definitions.

## Combat only

```python
from env import simulate

boards = [
    [{"champion": "DA_Taric19", "star": 2,
      "position": [0, 3], "items": []}],
    [{"champion": "DA_Olaf19", "star": 2,
      "position": [0, 3], "items": []}],
]

trajectory = simulate(boards, seed=42, snapshot_interval=5.0,
                      domain_randomization=False)
```

Input positions are `[row, column]` on each team's local 4×7 board, with row `0` at the front. Use canonical IDs from the local catalogs. Set the snapshot interval to the observation cadence you need; five seconds is a collection default.

## License

Project code is available under the [MIT license](LICENSE).
