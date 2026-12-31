# Gymfight Tactics

Gymfight Tactics is a Python simulator for Teamfight Tactics Set 19. It targets patch 19.2 and includes the rules needed to run games offline.

## Installation

Use Python 3.10 or later.

```sh
python -m pip install gymfight-tactics
```

## Play a game

The [Gymnasium](https://gymnasium.farama.org/) environment controls seven opponents. Each step lets you make one decision, such as buying a champion or moving a unit. The action mask tells you which choices are legal.

```python
from gymfight_tactics import TFTEnv

env = TFTEnv()
obs, info = env.reset(seed=42)
env.action_space.seed(42)

for _ in range(100):
    action = env.action_space.sample(mask=obs["action_mask"])
    obs, reward, terminated, truncated, info = env.step(action)
    if terminated or truncated:
        break

env.close()
```

To control all eight players, use `from gymfight_tactics import pettingzoo_env` and call `pettingzoo_env()`. It follows the [PettingZoo Agent Environment Cycle](https://pettingzoo.farama.org/api/aec/).

## Simulate a fight

Give each team a list of champions. Positions are `[row, column]` on a 4 × 7 board, with row zero at the front.

```python
from gymfight_tactics import simulate

blue = [{"champion": "DA_Taric19", "star": 2, "position": [0, 3]}]
red = [{"champion": "DA_Olaf19", "star": 2, "position": [0, 3]}]

fight = simulate([blue, red], seed=42)
print(fight["winner"], fight["duration"])
```

Each call returns one outcome. Inspect `fight["events"]` to trace the fight, or vary the seed across runs to estimate win rates. Use `domain_randomization=True` to see how sensitive the result is to uncertain timings and targeting ties. This is enabled by default in Gymnasium and PettingZoo.

**Research preview only.** Simulated outcomes can differ from live games. We discourage cheating and live-game automation.
