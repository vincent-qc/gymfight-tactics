"""Generate synthetic Set 19 positioning demonstrations from plausible lobbies.

Run python agent/data/gen/pos_strategy.py --boards 100. The teacher evaluates
all one-move neighbors against the visible lobby, without querying future
matchups or combat RNG. Scores are heuristics, not measured win probabilities.
"""
import numpy as np

from item_strategy import FIELDS, episode, roles, run_cli, scenario
from env.game.state import CHAMPIONS
from env.lib.hex import distance, to_global, xy


HOME = [to_global(0, divmod(i, 7)) for i in range(28)]
AWAY = [to_global(1, divmod(i, 7)) for i in range(28)]
CROSS = np.array([[distance(a, b) for b in AWAY] for a in HOME])
LOCAL = np.array([[distance(a, b) for b in HOME] for a in HOME])
DEPTH = np.arange(28) // 7
X = np.array([xy(p)[1] for p in HOME])
OPP_X = np.array([xy(p)[1] for p in AWAY])
LANE = np.abs(X[:, None] - X[None, :])


def strength(u):
    return 1 + .35 * (u.star-1) + .18 * len(u.items) + .08 * u.cost


def formation_score(game, player, pieces):
    """Build independent hex scores and pair interactions for one scouting view."""
    opponents = [p.board for p in game.living_players if p is not player and p.board]
    # Give each opponent equal weight. Reward tanks intercepting strong enemy
    # lanes, and carries keeping distance from the opposing front.
    pressure, nearest = np.zeros(28), np.zeros(28)
    for board in opponents:
        slots = [slot for slot, _ in board]
        weights = np.array([strength(u) for _, u in board])
        lanes = np.abs(X[:, None] - OPP_X[slots])
        pressure += np.average(np.exp(-lanes), axis=1, weights=weights)
        nearest += CROSS[:, slots].min(axis=1)
    pressure /= len(opponents)
    nearest /= len(opponents)

    scores, tanks, ranged = [], [], []
    for i, u in enumerate(pieces):
        reach = CHAMPIONS[u.champion]['base_stats']['attack_range']
        if roles(u.champion)[0] == 'tank':
            tanks.append(i)
            value = -3*DEPTH + 3*pressure - .16*np.abs(X-3.25)
        elif reach <= 2:
            # Short-range damage dealers should reach targets quickly without
            # contesting the most exposed tank hexes.
            value = -1.3*np.abs(DEPTH-(reach-1)) - .6*nearest - pressure
        else:
            ranged.append(i)
            value = 1.8*DEPTH + .6*nearest - 1.3*np.maximum(nearest-reach, 0) - pressure
        scores.append(strength(u)*value)
    scores = np.stack(scores)

    def evaluate(layouts):
        total = scores[np.arange(len(pieces)), layouts].sum(axis=1)
        if tanks and ranged:
            back = layouts[:, ranged, None]
            front = layouts[:, None, tanks]
            # Prefer a nearby tank between each carry and the enemy.
            cover = np.where(DEPTH[front] < DEPTH[back], np.exp(-.7*LANE[back, front]), 0.)
            total += 1.4*cover.max(axis=2).sum(axis=1)
        for group, penalty in ((ranged, .85), (tanks, .35)):
            if len(group) > 1:
                a, b = np.triu_indices(len(group), 1)
                slots = layouts[:, group]
                total -= penalty*(LOCAL[slots[:, a], slots[:, b]] == 1).sum(axis=1)
        return total

    return evaluate


def best_move(game, player, positions, evaluate, *, perturb=False):
    """Score each legal relocation and each unordered swap once."""
    moves = []
    occupied = {slot: i for i, slot in enumerate(positions)}
    for i, src in enumerate(positions):
        for dst in range(28):
            j = occupied.get(dst, i)
            if j < i or not game.can_move(player, int(src), dst):
                continue
            moves.append((i, j, dst))
    if not moves:
        return None
    layouts = np.tile(positions, (len(moves)+1, 1))
    i, j, dst = np.asarray(moves).T
    rows = np.arange(1, len(layouts))
    layouts[rows, j] = positions[i]
    layouts[rows, i] = dst
    scores = evaluate(layouts)
    best = int(scores.argmin() if perturb else scores.argmax())
    if abs(scores[best] - scores[0]) <= .05:
        return None
    i, _, dst = moves[best-1]
    return dict(type='move', source=int(positions[i]), target=dst)


def generate(env, seed, comp, phase):
    player = scenario(env, seed, comp, phase)
    game = env.game
    pieces = [u for _, u in player.board]
    evaluate = formation_score(game, player, pieces)
    states, labels = [], []
    # Mix ordinary fine tuning with recoveries from a misplaced unit after
    # a board transition. Never touch the bench or change the lineup.
    if game.rng.random() < .35:
        src = game.rng.choice(player.board)[0]
        dst = game.rng.choice([i for i in range(28) if game.can_move(player, src, i)])
        game.move_piece(player, src, dst)
    for _ in range(8):
        positions = np.array([player.slots.index(u) for u in pieces])
        action = best_move(game, player, positions, evaluate)
        if action is None:
            if labels:
                break
            # Already well placed. Perturb a single piece for a correction
            # instead of teaching an arbitrary move or an end-of-round action.
            change = best_move(game, player, positions, evaluate, perturb=True)
            if change is None:
                raise ValueError(f'No informative positioning choice on seed {seed}')
            game.apply(env.player, change)
            continue
        obs = env.observe()
        aid = env.action_id(action)
        if not obs['action_mask'][aid]:
            raise ValueError(f'Illegal move on seed {seed}: {action}')
        states.append({k: obs[k] for k in FIELDS})
        labels.append(aid)
        game.apply(env.player, action)
        env.steps += 1
        env.round_actions += 1
    return episode(states, labels)


if __name__ == '__main__':
    run_cli(generate, 'positions', 'Position', __doc__)
