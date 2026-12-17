"""Offline solo Set 19 augment BC. One episode includes rerolls and the final pick."""
import argparse
from collections import Counter
from functools import partial
from multiprocessing import get_context
import os
from pathlib import Path
import random
import tempfile

from tqdm import tqdm
from item_strategy import (AUGMENTS, BOARDS, CHAMPIONS, FIELDS, PHASES, RULES,
                           SUPPORTED, episode, save_episode, scenario, worker_env)

# Mobalytics Set 19 guide snapshot, Dec 2026. Nearest archetypes, not exact lineups.
# https://mobalytics.gg/tft/comps-guide/<slug> (also used by carousel_strategy).
GUIDES = {
    'firestarter': 'k-da-3M95xmCFeWuHZ2lPVRLkMsP3mRX',
    'heartsteel': 'heartsteel-3M8uF4U8l1AGAH7gvWpaiA04AtJ',
    'senna-steel': 'bling-and-blues-3NAAX3GWQOl2okdkLGYGFCz8ug9',
    'pentakayle': 'pentakill-3M903mMdDJkK3YVRKfQhdskxjzI',
    'goth-baddie': 'ad-fast-9-3MMhWYM8Qng0cq8ybEj4YAfHmIA',
}
# Only recognizable recommendations with local solo IDs. Unlisted offers
# still compete via the state-dependent scores below.
PICKS = {
    'firestarter': 'PartialAscension MissedConnections PandorasItemsI WorththeWait ExclusiveCustomization NoScoutNoPivot BuriedTreasuresIII BaronsLair GoldenGamble',
    'heartsteel': 'CapitalGainsI SmallGrabBag SliceOfLife Slammin SalvageBin ExclusiveCustomization BuriedTreasuresIII BaronsLair GoldenGamble',
    'senna-steel': 'CarveAPath SwordSmith1 HeroicGrabBag Swordsmith GlassCannon_Gold TrueDamage19_PainIntoPassion PrismaticTicket SwordOverflow',
    'pentakayle': 'ChampDelivery SliceOfLife SmallGrabBag Slammin SpeedyDoubleKill Pentakill19_GatheringStorm UpwardMobility BuriedTreasuresIII BaronsLair',
    'goth-baddie': 'LateGameSpecialist CarveAPath CapitalGainsI BirthdayReunion MoneyHungry_NotBroken Swordsmith LevelUp SwordOverflow UpwardMobility',
}
PREFERRED_AUGS = {k: {'DA_'+a for a in v.split()} for k, v in PICKS.items()}
POPULAR = Counter(a for ids in PREFERRED_AUGS.values() for a in ids)


def board(seed, kind):
    rng = random.Random(f'{kind}-{seed}')
    env = worker_env()
    phase = rng.choice(tuple(PHASES)[:3 if kind == 'augments' else 4])
    pick = PHASES[phase][0]-2
    prior = min(3, pick + int(kind == 'carousel'))
    # Use only scenarios with enough prior solo picks. Do not inject arbitrary
    # augments whose grant effects or automatic carousel picks were never applied.
    for _ in range(32):
        p = scenario(env, rng.getrandbits(62), rng.choice(tuple(BOARDS)), phase)
        g = env.game
        if len(p.augments) >= prior:
            break
    else:
        raise RuntimeError(f'No compatible board for {kind} seed {seed}')
    g.round = RULES['augment_rounds'][pick][1] if kind == 'augments' else 4
    g.round_index = 3 + 7*pick + g.round-1
    # scenario() sampled a different round. Remove current/future selections.
    for other in g.living_players:
        for a in other.augments[prior:]:
            other.augment_state.pop(a, None)
        del other.augments[prior:]
    # Infer the likely comp from visible units, avoiding access to future rolls.
    field = {u.champion for _, u in p.board}
    def overlap(name):
        early, mid, late = BOARDS[name]
        current = (early, mid, late)[min(pick, 2)]
        return 2*len(field.intersection(current)) + len(field.intersection(late))
    comp = max(BOARDS, key=overlap)
    return env, p, comp, rng


def eligible(g, p, tier):
    """Mirror GameAugments.offer_augment for the replacement expectation."""
    variants = {t for a in p.augments for t in AUGMENTS[a]['tags'] if t.startswith('Augment.Variant.')}
    stage = ('Early', 'Mid', 'Late')[g.stage-2]
    for a in sorted(SUPPORTED):
        row = AUGMENTS[a]
        tags = row.get('tags', [])
        if a in p.augments or row['tier'] != f'tier{tier}' or variants.intersection(tags):
            continue
        rounds = [t.split('.')[-1] for t in tags if t.startswith('Augment.RoundVariant.')]
        if rounds and stage not in rounds:
            continue
        if not row.get('trait') or g.trait_units(p, row['trait']):
            yield a


def scores(g, p, comp, pool):
    traits = Counter(t for _, u in p.board for t in CHAMPIONS[u.champion]['traits'])
    econ_tag = 'Augment.Category.Economic'
    prior_econ = sum(econ_tag in AUGMENTS[a]['tags'] for a in p.augments)
    need = min(1., (100-p.hp)/90 + .18*(g.stage-2))
    values = {}
    for a in pool:
        row = AUGMENTS[a]
        tags = row['tags']
        combat = row['classification'] == 'combat'
        econ = econ_tag in tags
        items = 'Augment.Category.GrantsItems' in tags
        # Stage and resource heuristics, not measured win rates.
        timing = .45
        fit = min(1., traits[row.get('trait')]/3)
        context = .5
        if combat:
            timing = .42 + .55*need
            context = min(1., .4 + .25*prior_econ + .35*need)
        if econ:
            timing = .95 - .65*need
            context = max(0., 1 - p.gold/75 - .3*prior_econ)
            fit = max(fit, .65 if comp == 'goth-baddie' else .25)
        if items:
            fit = max(fit, min(1., len(p.items)/4))
            context = .85 if len(p.items) % 2 else .55
        if 'Augment.Category.Reroll' in tags:
            fit = max(fit, .75 if p.level <= 6 and comp != 'goth-baddie' else .1)
        guide = 1. if a in PREFERRED_AUGS[comp] else min(.55, .15*POPULAR[a])
        values[a] = .4*guide + .3*timing + .2*fit + .1*context
    return values


def generate(seed):
    env, p, comp, rng = board(seed, 'augments')
    g = env.game
    g.phase = 'augment'
    tier = int(g.augment_pattern[g.stage-2])
    values = scores(g, p, comp, eligible(g, p, tier))
    for _ in range(3):
        p.augment_offers.append(g.offer_augment(p, tier, p.augment_offers))
    states, labels = [], []
    while True:
        offers = p.augment_offers
        best = max(range(3), key=lambda i: (values[offers[i]], rng.random()))
        action = dict(type='choose_augment', index=best)
        slots = [i for i in range(3) if i != best and i not in p.augment_rerolled]
        if slots:
            # Keep the best visible offer. Never peek at the next random draw.
            backup = values[offers[best]]
            unseen = [v for a, v in values.items() if a not in offers]
            gain = sum(max(0., v-backup) for v in unseen)/max(1, len(unseen))
            if gain > .035:
                worst = min(slots, key=lambda i: (values[offers[i]], rng.random()))
                action = dict(type='reroll_augment', index=worst)
        obs = env.observe()
        states.append({k: obs[k] for k in FIELDS})
        labels.append(env.action_id(action))
        if action['type'] == 'choose_augment':
            return episode(states, labels)
        g.apply(p.index, action)
        env.round_actions += 1
        env.steps += 1


def write(seed, *, output, generator):
    path = output/f'{seed}.npz'
    if path.exists():
        return 0
    data = generator(seed)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        name = Path(tmp)/'episode.npz'
        save_episode(name, data)
        os.link(name, path)
    return len(data['labels'])


def run(kind, generator):
    parser = argparse.ArgumentParser(description=f'Generate solo TFT {kind} BC episodes')
    parser.add_argument('--boards', type=int, default=1000)
    parser.add_argument('--seed', type=int, default=0, help='first scenario ID')
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1]/'bc'/kind)
    args = parser.parse_args()
    if args.seed < 0 or min(args.workers, args.boards) < 1:
        parser.error('Use positive boards/workers and a nonnegative seed')
    args.output.mkdir(parents=True, exist_ok=True)
    worker = partial(write, generator=generator, output=args.output)
    ids = range(args.seed, args.seed+args.boards)
    made = actions = 0
    with get_context('spawn').Pool(args.workers) as pool:
        for n in tqdm(pool.imap_unordered(worker, ids, chunksize=8), total=args.boards, desc=kind):
            actions += n
            made += int(n > 0)
    print(f'{made} new episodes | {actions} actions | {args.boards-made} skipped | {args.output}')


if __name__ == '__main__':
    run('augments', generate)
