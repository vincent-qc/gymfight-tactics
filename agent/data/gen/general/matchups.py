"""CPU-only matchup sampling and simulation. Spawned workers never import MLX."""
from copy import deepcopy
from itertools import combinations
import os
import tempfile
from pathlib import Path
import random
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from item_strategy import BOARDS, PHASES, scenario, worker_env
from agent.data import FIELDS, SCHEMA, episode, save_episode
from env.game.gym import CHAMP_INDEX, ITEM_INDEX, AUGMENT_INDEX
from env.game.state import RECIPES

KINDS = ('items', 'positions', 'board')
ECON = ('buy', 'sell', 'level')
TRAIN_KINDS = KINDS * 3 + ECON
DEFAULT_RUN = HERE.parents[1] / 'evaluator'
DEFAULT_OUTPUT = HERE.parents[1] / 'bc/general'


def init_worker():
    """Avoid rehashing the full rule catalog for identical paired configs.

    Only installed in isolated pool processes. Model/rule edits require a new run.
    """
    from env.combat import engine
    original = engine.model_manifest
    previous = None

    def manifest(config):
        nonlocal previous
        if previous is None or previous['config'] != config:
            previous = original(config)
        return previous

    engine.model_manifest = manifest


def options(game, p, kind):
    """One complete craft + equip, relocation/swap, or bench substitution."""
    if kind in ECON:
        # Only compare transactions that immediately change the fielded team.
        if kind == 'buy':
            if game.shop_disabled(p):
                return
            prefixes = [[dict(type='buy', index=i)] for i, cid in enumerate(p.shop)
                        if cid and game.can_buy(p, i) and all(u.champion != cid for u in p.slots if u)]
        elif kind == 'sell':
            prefixes = [[dict(type='sell', slot=i)] for i, u in p.board if not u.items and not u.rounds_fought]
        else:
            if p.level >= 9 or not p.bench:
                return
            trial = deepcopy(p)
            prefix = []
            while trial.level == p.level:
                if trial.gold < game.xp_price(trial):
                    return
                game.buy_xp(trial)
                prefix.append(dict(type='buy_xp'))
            prefixes = [prefix]
        for prefix in prefixes:
            trial = alternate(game, p, prefix)
            for src, unit in trial.bench:
                if kind == 'buy' and unit.champion != p.shop[prefix[0]['index']]:
                    continue
                for dst in range(28):
                    if kind == 'sell' and dst != prefix[0]['slot']:
                        continue
                    if kind == 'buy' and not trial.slots[dst]:
                        continue
                    if kind == 'level' and trial.slots[dst]:
                        continue
                    if game.can_move(trial, src, dst):
                        yield prefix + [dict(type='move', source=src, target=dst)]
    elif kind == 'items':
        choices = []
        for i, item in enumerate(p.items):
            if 'Component' not in item:
                choices.append((item, i, []))
        for i, j in combinations(range(len(p.items)), 2):
            item = RECIPES.get(tuple(sorted((p.items[i], p.items[j]))))
            if item:
                choices.append((item, len(p.items)-2, [dict(type='combine', a=i, b=j)]))
        for item, idx, prefix in choices:
            for slot, unit in p.board:
                if game.can_equip(unit, item):
                    yield prefix + [dict(type='equip', item=idx, slot=slot)]
    else:
        for src, unit in (p.bench if kind == 'board' else p.board):
            for dst in range(28):
                other = p.slots[dst]
                if kind == 'board' and (not other or other.champion == unit.champion):
                    continue
                if kind == 'positions' and other and dst < src:
                    continue
                if game.can_move(p, src, dst):
                    yield [dict(type='move', source=src, target=dst)]


def setup(seed, kind, limit, opponents):
    """Recreate the same initial state independently in screening and verification."""
    rng = random.Random(seed)
    env = worker_env()
    for _ in range(32):
        p = scenario(env, rng.getrandbits(62), rng.choice(tuple(BOARDS)), rng.choice(tuple(PHASES)))
        moves = list(options(env.game, p, kind))
        if moves:
            break
    else:
        raise RuntimeError(f'No legal {kind} proposal for {seed}')
    rng.shuffle(moves)
    others = [v for v in env.game.living_players if v != p]
    rng.shuffle(others)
    return env, p, [[]] + moves[:limit], others[:opponents]


def encode(p, stage):
    # 9 unit tokens and a context token with stage, level, gold and augments.
    x = np.zeros((10, 6), dtype=np.int16)
    for i, (slot, u) in enumerate(p.board):
        x[i, :3] = CHAMP_INDEX[u.champion], slot+1, u.star
        x[i, 3:3+len(u.items)] = [ITEM_INDEX[it] for it in u.items]
    x[9, :3] = stage, p.level, p.gold
    x[9, 3:3+len(p.augments)] = [AUGMENT_INDEX[a] for a in p.augments]
    return x


def alternate(game, player, actions):
    # Only the controlled player's slots and inventory change. Keep the initial
    # state intact for the other candidates and for pre-action BC observations.
    if actions and actions[0]['type'] in ('buy', 'sell', 'buy_xp'):
        trial = deepcopy(game)
        for action in actions:
            trial.apply(player.index, action)
        return trial.players[player.index]
    p = deepcopy(player)
    for a in actions:
        if a['type'] == 'move':
            game.move_piece(p, a['source'], a['target'])
        elif a['type'] == 'combine':
            game.combine_items(p, a['a'], a['b'])
        else:
            game.equip(p, a['item'], a['slot'])
    return p


def features(job):
    seed, kind, limit, opponents = job
    env, p, candidates, others = setup(*job)
    g = env.game
    enemy = [encode(o, g.stage) for o in others]
    own = [encode(alternate(g, p, a), g.stage) for a in candidates]
    return np.array([[x, y] for x in own for y in enemy]), len(enemy)


def simulate(g, own, enemy, seed):
    boards = [g.combat_board(own), g.combat_board(enemy)]
    result = g.combat_backend(boards, seed=seed, stage=g.stage, snapshot_interval=45.,
                              domain_randomization=False,
                              augments=[g.combat_augments(own, 0), g.combat_augments(enemy, 1)])
    if result['truncated']:
        raise RuntimeError(f'Incomplete fight for seed {seed}')
    survivors = result['survivors']
    counts = [sum(u['team'] == t for u in survivors) for t in range(2)]
    hp = [sum(u['hp'] for u in survivors if u['team'] == t) for t in range(2)]
    win = {0: 1., 1: 0., None: .5}[result['winner']]
    return [win, *counts, *hp]


def outcomes(g, p, candidates, others, seed, repeats):
    # Common random numbers across alternative actions on the same board.
    return np.array([np.mean([simulate(g, alternate(g, p, moves), opponent,
                                      (seed*1009 + j*repeats + i) % 2**32)
                               for j, opponent in enumerate(others) for i in range(repeats)], axis=0)
                     for moves in candidates], dtype=np.float32)


def label(task):
    job, repeats = task
    env, p, moves, others = setup(*job)
    g = env.game
    x = np.array([[encode(alternate(g, p, a), g.stage), encode(others[0], g.stage)] for a in moves])
    y = outcomes(g, p, moves, others, job[0], repeats)
    return x, y


def rank_label(task):
    job, repeats = task
    env, p, moves, others = setup(*job)
    g = env.game
    boards = [alternate(g, p, a) for a in moves]
    x = np.array([[encode(b, g.stage), encode(others[0], g.stage)] for b in boards])
    samples = np.array([[simulate(g, b, others[0], (job[0]*1009+i) % 2**32)
                         for i in range(repeats)] for b in boards], dtype=np.float32)
    y = samples.mean(axis=1)
    delta = utility(samples)[1] - utility(samples)[0]
    gap = float(np.diff(utility(y))[0])
    agreement = np.mean(np.sign(gap)*np.sign(delta))
    return x, y, np.float32(max(0., agreement))


def utility(prediction):
    """Win first, with signed survivor and HP margins to distinguish close alternatives."""
    win, own, opp, hp, enemy_hp = np.moveaxis(prediction, -1, 0)
    return win + .06*np.tanh((own-opp)/4) + .04*np.tanh((hp-enemy_hp)/4000)


def verify(task):
    job, shortlist, repeats, output, margin = task
    env, p, moves, others = setup(*job)
    candidates = [moves[i] for i in [0, *shortlist]]
    calls = len(candidates)*len(others)*repeats
    scores = utility(outcomes(env.game, p, candidates, others, job[0], repeats))
    best = int(scores.argmax())
    if best == 0 or scores[best] - scores[0] <= margin:
        return 0, calls
    states, labels = [], []
    for action in candidates[best]:
        obs = env.observe()
        states.append({k: obs[k] for k in FIELDS})
        labels.append(env.action_id(action))
        env.game.apply(env.player, action)
        env.steps += 1
        env.round_actions += 1
    # Publish only complete files. Concurrent runs must never overwrite data.
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        path = Path(tmp)/'episode.npz'
        save_episode(path, episode(states, labels))
        os.link(path, output / f'{job[1]}-{job[0]}.npz')
    return len(labels), calls
