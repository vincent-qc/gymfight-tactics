"""Stratified BC exercises for every Gym action and every solo augment.

These are synthetic reachability labels, not rankings of strategically good plays.
The optional catalog supplement is kept separate from solo trajectories.
"""
import argparse
from collections import Counter
from pathlib import Path
import random

from item_strategy import BOARDS, roles, worker_env
from agent.data import episode, save_episode
from env.game.augments import SUPPORTED
from env.game.engine import Match
from env.game.gym import ACTIONS, AUGMENT_IDS
from env.game.loot import BASIC_COMPONENTS
from env.game.state import AUGMENTS, CHAMPIONS, COMPLETED, RULES


SOLO = {cid for cid in SUPPORTED if 'Augment.RoundVariant.None' not in AUGMENTS[cid]['tags']}


def place(g, p, cid, slot, items=()):
    if cid in g.unlocks:
        p.unlocked.add(cid)
    unit = g.acquire(p, cid, items=items)
    p.slots[p.slots.index(unit)] = None
    if p.slots[slot]:
        raise ValueError(f'Occupied slot {slot}')
    p.slots[slot] = unit


def members(g, trait):
    return sorted((c for c, v in CHAMPIONS.items() if trait in v['traits']),
                  key=lambda c: (c in g.unlocks, CHAMPIONS[c]['cost']))


def lineup(g, p, blocked=(), required=()):
    """Fill around the decision, keeping tanks forward and carries behind."""
    core = g.rng.choice(tuple(BOARDS.values()))[min(2, g.stage-2)]
    for cid in (*required, *core):
        if len(p.board) >= p.level - 1:
            break
        if p.has(cid):
            continue
        front = roles(cid)[0] in ('tank', 'melee')
        slots = [i for i in range(28) if i not in blocked and not p.slots[i] and (i < 14) == front]
        place(g, p, cid, g.rng.choice(slots))


def offers(g, p, target=None):
    """Condition on the desired pick without relaxing solo eligibility."""
    g.phase = 'augment'
    pick = g.stage - 2
    if target:
        g.augment_pattern[pick] = int(AUGMENTS[target]['tier'][-1])
    tier = g.begin_augment_pick(p, pick)
    if target:
        if target in SOLO:
            target = g.offer_augment(p, tier, SUPPORTED - {target})
        p.augment_offers.append(target)
    while len(p.augment_offers) < 3:
        p.augment_offers.append(g.offer_augment(p, tier, p.augment_offers))
    g.rng.shuffle(p.augment_offers)


def planning(g, p, action):
    kind = action['type']
    slot = action.get('source', action.get('slot'))
    tool = action.get('consumable')
    required = ()
    if kind in ('sell', 'move', 'equip', 'consumable') and tool != 'reforger':
        items = ['DA_Deathblade'] if tool in ('remover', 'golden_remover', 'masterwork') else []
        candidates = [c for c, v in CHAMPIONS.items() if c not in g.unlocks
                      and v['cost'] <= (1 if tool == 'tiny_duplicator' else 3)]
        place(g, p, g.rng.choice(candidates), slot, items)
    if kind == 'bias':
        band = members(g, 'DA_Heartsteel19')
        place(g, p, band[0], slot)
        required = band[1:6]
    elif kind == 'instrument':
        required = members(g, 'DA_OceanSong19')[:5]
    elif kind == 'record_side':
        required = members(g, 'DA_TrueDamage19')[:3]
    lineup(g, p, (slot,), required)
    if kind == 'equip' or tool == 'reforger':
        p.items = g.rng.sample(COMPLETED, 20)
    elif kind == 'combine':
        p.items = g.rng.choices(BASIC_COMPONENTS, k=20)
    if tool:
        g.grant_consumable(p, tool)
    if kind == 'place_dummy':
        p.augment_offers = [action['augment']]
        g.select_augment(p, 0)
    elif kind == 'choose_item':
        if action['index'] == 5:
            p.augment_offers = ['DA_GoodFOURtune']
            g.select_augment(p, 0)
        else:
            g.offer_anvil(p, 'radiant')


def prepare(env, seed, action=None, augment=None):
    rng = random.Random(seed)
    # Resample real carousel layouts for the rare 11- and 13-slot choices.
    for _ in range(1024):
        g = env.game = Match(rng.getrandbits(62), domain_randomization=False)
        env.steps = env.round_actions = 0
        env.player = rng.randrange(8)
        p = g.players[env.player]
        g.sell(p, 3)
        g.stage, g.round = 4, 5
        choosing = augment or action['type'] in ('choose_augment', 'reroll_augment')
        if choosing:
            tags = AUGMENTS[augment]['tags'] if augment else ()
            picks = [i for i, name in enumerate(('Early', 'Mid', 'Late'))
                     if 'Augment.RoundVariant.' + name in tags]
            g.stage, g.round = RULES['augment_rounds'][rng.choice(picks or range(3))]
        elif action['type'] == 'choose_carousel':
            g.round = 4
        g.round_index = 3 + 7*(g.stage-2) + g.round-1
        p.level, p.gold = g.stage*2, rng.randint(18, 60)
        g.pool.refresh(g, p)
        if choosing:
            trait = AUGMENTS[augment].get('trait') if augment else None
            lineup(g, p, required=members(g, trait)[:1] if trait else ())
            offers(g, p, augment)
            if augment:
                action = dict(type='choose_augment', index=p.augment_offers.index(augment))
        elif action['type'] == 'choose_carousel':
            p.hp = 30
            g.setup_carousel()
            if action['index'] >= len(g.carousel):
                continue
            lineup(g, p)
        else:
            planning(g, p, action)
        return action
    raise RuntimeError(f'No carousel layout for {action}')


def generate(seed, *, action=None, augment=None):
    env = worker_env()
    selected = prepare(env, seed, action, augment)
    g = env.game
    data = episode([env.observe()], [env.action_id(selected)])
    g.apply(env.player, selected)
    g.pool.audit(g)
    return data


def cases(seed, include_special=False):
    for index, action in enumerate(ACTIONS):
        yield f'action-{index}', dict(seed=seed + index, action=action)
    for i, cid in enumerate(AUGMENT_IDS):
        if cid in SOLO or include_special:
            yield f'augment-{cid}', dict(seed=seed + len(ACTIONS) + i, augment=cid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=0)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true', help='execute without writing files')
    mode.add_argument('--output', type=Path, help='new episode directory')
    parser.add_argument('--include-special', action='store_true',
                        help='also rehearse non-solo catalog IDs under special/')
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True)
        if args.include_special:
            (args.output/'special').mkdir()
    counts = Counter()
    for name, job in cases(args.seed, args.include_special):
        try:
            data = generate(**job)
        except Exception as exc:
            raise RuntimeError(f'Failed {name}, seed {job["seed"]}') from exc
        special = 'augment' in job and job['augment'] not in SOLO
        if args.output:
            folder = args.output/'special' if special else args.output
            save_episode(folder/f'{name}.npz', data)
        counts['special' if special else 'solo' if 'augment' in job else 'action'] += 1
    print(f"{counts['action']} action IDs | {counts['solo']} solo picks | "
          f"{counts['special']} synthetic-only picks | {sum(counts.values())} decisions")


if __name__ == '__main__':
    main()
