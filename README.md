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

![A late hit prompts a trial delay of 0.50 seconds. After review on held-out fights, the selected baseline determines the next uniform sampling interval.](assets/delay-calibration.svg)

*Figure 1. Fitting a first-hit delay. The labels in step 4 give the baseline delays, and the bars show the full sampling intervals. All times are illustrative.*

### Locating the first contradiction

We reconstruct both boards from a recording and replay the fight across several random seeds. We compare only visible events, starting with the earliest disagreement. A late hit can give a unit time to cast, changing the targets and damage totals for the rest of the fight. Counting each later mismatch as a separate error would obscure the cause.

In Figure 1, the target loses health between 0.40 and 0.50 seconds after the cast begins. All three simulated hits land after 0.60 seconds. We trace the damage event back to the cast and target selection. Both agree with the recording, so we test a shorter delay. If the caster had targeted a different unit, we would investigate targeting first.

### Fitting the delay

For a spell with an unknown first-hit time, let $b_t$ be the current baseline delay in seconds. The [local search](training/repair/local.py) tests nearby values, halving the step size after each pass. We evaluate each candidate $b$ on the same $N$ fights and $K$ seeds so that a lucky sequence of critical strikes is less likely to favor one candidate.

$$
\hat b = \underset{b \in \mathcal C_t}{\arg\min}\;
\frac{1}{NK} \sum_{i=1}^{N} \sum_{k=1}^{K}
\ell_{\mathrm{end}}\bigl(S(x_i,b,s_k), y_i\bigr)
$$

Here $\mathcal C_t$ includes the current baseline, $S(x_i,b,s_k)$ is the simulated final board for starting state $x_i$ and seed $s_k$, and $y_i$ is the observed final board. The [default loss](training/repair/scores.py) penalizes differences in survivor identities and positions. The first contradiction tells us **what to vary**. The score tells us **whether the change helps across fights**.

### Updating the distribution

We review the best candidate on held-out fights. If we adopt it, $b_{t+1}=\hat b$. Otherwise $b_{t+1}=b_t$. The [runtime sampler](env/combat/domain.py) then derives the new distribution for the first-hit delay $D$ from that baseline.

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
