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

## About

Gymfight Tactics is a Python simulator for Teamfight Tactics. You can play against seven built-in opponents with [Gymnasium](https://gymnasium.farama.org/), control all eight players with [PettingZoo](https://pettingzoo.farama.org/), or replay a single fight from two starting boards.

The simulator targets [patch 19.2](training/PATCH_19_2.md). The source repository also includes a [combat viewer](visualizer/).

## Installation

Install [Gymfight Tactics from PyPI](https://pypi.org/project/gymfight-tactics/) with Python 3.10 or later.

```sh
pip install gymfight-tactics
```

The package includes the Set 19 rules and installs Gymnasium, PettingZoo and NumPy. To install a local checkout, run `python -m pip install .` from the repository root.

## API

In Gymnasium, each call to `step` makes one decision, such as buying a champion or moving a unit. This example uses `action_mask` to sample up to 100 legal actions.

```python
from gymfight_tactics import TFTEnv

env = TFTEnv(domain_randomization=True)
obs, info = env.reset(seed=42)

for _ in range(100):
    action = env.action_space.sample(mask=obs["action_mask"])
    obs, reward, terminated, truncated, info = env.step(action)
    if terminated or truncated:
        break

env.close()
```

The environment controls the other seven players and resolves combat when everyone is ready. Call `env.combat_replays()` to inspect the most recent fights.

<details>
<summary>Control all eight players with PettingZoo</summary>

The [Agent Environment Cycle](https://pettingzoo.farama.org/api/aec/) interface gives each player a turn when they have a decision to make.

```python
from gymfight_tactics import pettingzoo_env

game = pettingzoo_env()
game.reset(seed=42)

for player in game.agent_iter(max_iter=100):
    obs, reward, terminated, truncated, info = game.last()
    action = None
    if not (terminated or truncated):
        action = game.action_space(player).sample(mask=obs["action_mask"])
    game.step(action)

game.close()
```

</details>

<details>
<summary>Simulate a single fight</summary>

Each player places units on a 4 × 7 board. Positions are `[row, column]`, with row zero at the front.

```python
from gymfight_tactics import simulate

blue = [{"champion": "DA_Taric19", "star": 2, "position": [0, 3]}]
red = [{"champion": "DA_Olaf19", "star": 2, "position": [0, 3]}]

fight = simulate([blue, red], seed=42)
print(fight["winner"], fight["duration"])
```

Use `fight["events"]` to inspect individual actions and `fight["snapshots"]` to see how both boards changed over time. Each call returns one outcome. To estimate a win rate, run the same boards with different seeds and count the wins for each side.

</details>

### Domain randomization

We recommend leaving `domain_randomization=True` when comparing teams or positioning. A carry might survive just long enough to cast because of a small error in our estimate of when an enemy spell lands. Replaying the fight across several seeds with slightly different timings helps you see whether the placement still works when that estimate changes.

At the start of each fight, the simulator samples uncertain spell timings and picks a random order for breaking targeting ties. Gymnasium and PettingZoo enable this by default. For a single fight, pass `domain_randomization=True` to `simulate()` to opt in.

Set `domain_randomization=False` to hold those assumptions fixed while debugging a mechanic. Ordinary game randomness, such as critical strikes, still varies with the seed.

## Methodology

![A gameplay clip and three simulated fights agree on the target and cast start. The simulated hits land too late, so we test a shorter delay on other fights.](assets/calibration.svg)

*Figure 1. Fitting the delay between a spell cast and its first hit. The timings are illustrative.*

We start with a video where we can reconstruct both boards. We record each champion's position, star level and items, then replay the fight across several seeds. We compare only what we can see in the footage.

We look for the **first contradiction**. A spell that lands late might give an enemy time to cast, changing every target and damage total that follows. In Figure 1, the target loses health 0.4 to 0.5 seconds after the cast begins. Even the earliest simulated hit lands after 0.6 seconds. We trace the hit back through the event log. The target and cast start both match the video, so we test a shorter delay.

At the start of each fight, we sample each uncertain timing uniformly from its current range. All copies of a champion share the same timing for the rest of combat. This [domain randomization](env/combat/domain.py) exposes the agent to several plausible timings during training while keeping known values fixed.

To fit the delay distribution, we replay the original and proposed settings with the same seeds. We then check the proposed range on other fights. If the shorter delay consistently explains the observed hits, we update the range. If the footage is inconclusive, we leave it unchanged. See the [calibration notes](training/README.md) for details.

---

**Research preview only.** We do not encourage cheating or the use of this simulator to automate live games.
