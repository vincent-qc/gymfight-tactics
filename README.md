<p align="center">
  <img src="assets/logo.svg" alt="Gymfight Tactics" width="640">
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

At combat start, the simulator samples uncertain timings once per champion. All copies of that champion share the draw for the entire fight. A separate random stream breaks targeting ties after distance and priority rules have been applied. Gymnasium and PettingZoo enable this by default. For a single fight, pass `domain_randomization=True` to `simulate()` and inspect the draws in `fight["domain_randomization"]["parameters"]`.

Set `domain_randomization=False` to hold those assumptions fixed while debugging a mechanic. Ordinary game randomness, such as critical strikes, still varies with the seed.

## Methodology

![Compare a recording with seeded replays, trace the first disagreement, test a candidate on matched inputs, and review it on other fights before updating the rules or parameter distribution.](assets/combat-calibration.svg)

*Figure 1. Calibrating the combat simulator. Circles show the current model and diamonds show the candidate. In this illustrative example, the candidate improves fights A and C but makes fight B worse.*

### Locating the first contradiction

We reconstruct both boards from a recording and replay the fight across several random seeds. We compare visible events in order. In Figure 1, the unit moves from C3 to D3 in every replay, then attacks B instead of A. The damage totals differ too, but the two targets may have different defenses. We check range and target priority before changing the damage calculation.

Other discrepancies lead to different tests. If a unit takes a different path, we check which hexes were occupied. If a cast starts early, we trace mana gains and lockouts. A disagreement suggests a hypothesis. A replay with a different random draw may also explain it.

### Comparing candidate models

Write the simulator at iteration $t$ as $M_t=(r_t,q_t)$, where $r_t$ contains the rules and fixed values, and $q_t$ describes the parameters sampled when domain randomization is enabled. A [candidate](training/repair/hypotheses.py) can change a rule, an estimated value, or both. We evaluate each candidate on the same $N$ starting boards and $K$ seeds to reduce variation from chance events such as critical strikes.

$$
L(M) = \frac{1}{NK} \sum_{i=1}^{N} \sum_{k=1}^{K}
\ell_{\mathrm{end}}\bigl(S(x_i,M,s_k), y_i\bigr)
$$

Here $S(x_i,M,s_k)$ is the simulated final board for starting state $x_i$ and seed $s_k$. The [ending loss](training/repair/scores.py) compares it with the observed board $y_i$ using survivor identities and positions. We also inspect individual fights because a lower average can hide regressions.

### Reviewing an update

We select a candidate $M'=(r',q')$ before checking it on a separate set of fights. The [calibration harness](training/repair/README.md) produces a patch for review. We adopt it only after examining the new behavior and any regressions.

$$
(r_{t+1},q_{t+1}) =
\begin{cases}
(r',q') & \text{if approved},\\
(r_t,q_t) & \text{otherwise}.
\end{cases}
$$

A change to target priority can leave the parameter distribution unchanged. A change to a timing estimate can move the interval from which the simulator draws a value.

### Example of a timing update

When a spell's first-hit time is unknown, the [local search](training/repair/local.py) tests nearby baseline delays and halves the step size after each pass. Given the reviewed baseline $b_{t+1}$ in seconds, the [runtime sampler](env/combat/domain.py) draws the first-hit delay $D_{t+1}$ as follows.

$$
\begin{aligned}
w &= \max(0.05,\;0.2\,b_{t+1}),\\
D_{t+1} &\sim \mathrm{Uniform}\!\left(
\max(0,b_{t+1}-w),\;b_{t+1}+w
\right).
\end{aligned}
$$

For example, changing the baseline from 0.625 to 0.50 seconds moves the sampling interval from **[0.50, 0.75]** to **[0.40, 0.60]** seconds. The 20% margin and 50 ms minimum half-width are fixed engineering choices. We fit the baseline and review each update manually. The interval does not estimate statistical confidence.

---

**Research preview only.** We do not encourage cheating or the use of this simulator to automate live games.
