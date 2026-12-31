"""Dataset aggregation with a caller-supplied expert on learner-visited states."""
import random
from pathlib import Path

from env.game.gym import ACTIONS
from .data import episode, check_action, save_episode
from .model import FIELDS
from .train import fit


def explore_action(mask, rng):
    """Sample a legal type first so the many move IDs don't dominate."""
    groups = {}
    for index in mask.nonzero()[0]:
        groups.setdefault(ACTIONS[index]['type'], []).append(int(index))
    return rng.choice(rng.choice(list(groups.values())))


def rollout(env, model, expert, *, beta, seed, greedy=True, explore=0., on_decision=None):
    """expert(obs) returns a legal Gym ID without advancing the environment."""
    if not 0 <= beta <= 1:
        raise ValueError('beta must be in [0,1]')
    if not 0 <= explore <= 1:
        raise ValueError('explore must be in [0,1]')
    rng = random.Random(seed)
    exploration = random.Random(f'explore-{seed}')
    obs, _ = env.reset(seed=seed)
    hidden = None
    states, labels, played = [], [], []
    model.eval()
    agreements = 0
    while True:
        states.append({k: obs[k].copy() for k in FIELDS})
        label = check_action(obs, expert(obs))
        # Update memory even when following the teacher.
        learner, hidden = model.act(obs, hidden, greedy=greedy)
        if rng.random() < beta:
            action = label
        elif explore and exploration.random() < explore:
            action = explore_action(obs['action_mask'], exploration)
        else:
            action = learner
        labels.append(label)
        played.append(action)
        agreements += int(learner == label)
        if on_decision and on_decision(len(labels), agreements):
            return None
        obs, _, terminated, truncated, _ = env.step(action)
        if terminated or truncated:
            return episode(states, labels, played)


def dagger(env, model, optimizer, expert, initial, output, *, betas, games=1,
           seed=0, greedy=True, explore=0., **fit_options):
    """One supervised update over all BC + DAgger episodes after each round."""
    if games < 1:
        raise ValueError('Need at least one game per round')
    folder = Path(output)
    folder.mkdir(parents=True, exist_ok=True)
    dataset = list(initial)
    history = []
    for i, beta in enumerate(betas):
        for j in range(games):
            game_seed = seed + i*games + j
            data = rollout(env, model, expert, beta=beta, seed=game_seed, greedy=greedy, explore=explore)
            path = folder / f'round-{i}-seed-{game_seed}.npz'
            save_episode(path, data)
            dataset.append(path)
        metrics = fit(model, optimizer, dataset, seed=seed+i, **fit_options)
        history.append(dict(beta=beta, episodes=len(dataset), epochs=metrics))
    return history
