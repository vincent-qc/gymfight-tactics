"""Generate short, synthetic Set 19 item-planning sequences for BC, offline.

Run directly with python agent/data/gen/item_strategy.py --boards 100.
Opener and cap anchors use https://tftacademy.com/tierlist/comps/set-19-<slug>.
Intermediate boards, substitutions and scoring weights are heuristics.
"""
import argparse
from collections import Counter
from functools import lru_cache, partial
from multiprocessing import get_context
from pathlib import Path
import random
import sys

from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.data import FIELDS, episode, save_episode
from env.game.engine import Match
from env.game.gym import TFTEnv
from env.game.loot import BASIC_COMPONENTS
from env.game.market import SharedPool
from env.game.state import CHAMPIONS, RECIPES, RULES, Player, SOURCE_TO_ID


def units(names):
    return tuple(SOURCE_TO_ID[f'DA_{name}19'] for name in names.split())


# Ordered cores. Late boards can retain a bridge unit when a legendary is missing.
COMPS = {
    'firestarter': (
        'Lillia Neeko Gragas Ekko',
        'Neeko Lillia Gragas Ekko Kaisa Evelynn Braum',
        'Ahri Leona Kaisa Evelynn Gragas Lillia AkaliKDA Garen Nidalee'),
    'senna-steel': (
        'Kennen Lillia Qiyana Senna',
        'Kennen Sett Ezreal Lucian Galio Senna KSante',
        'Senna KSante Kennen Sett Ezreal Lucian Galio Akali_TrueDamage Qiyana'),
    'heartsteel': (
        'Elise Sett Kayn Ezreal',
        'Kayn Sett Ezreal Elise KSante Neeko Yone',
        'Kayn Sett KSante Yone Leona Neeko Aphelios Alune DrMundo'),
    'pentakayle': (
        'Olaf Gnar Annie Karthus',
        'Olaf Gnar Annie Karthus Swain Viego Ekko',
        'Olaf Karthus Kayle Yorick Viego Swain Mordekaiser Garen Locke'),
    'goth-baddie': (
        'Elise Sett Lucian Ezreal',
        'Elise Sett Lucian Ezreal Jax Bard Galio',
        'Jax Bard Galio Leona Zeri Vi DrMundo Nunu Rell'),
}
BOARDS = {name: tuple(map(units, stages)) for name, stages in COMPS.items()}
# Item preferences for temporary holders and late carries from the same guides.
PREFERRED = {
    units(name)[0]: {'DA_'+i for i in items.split()} for name, items in [
        ('Neeko', 'SpearOfShojin JeweledGauntlet'), ('Ahri', 'SpearOfShojin JeweledGauntlet VoidStaff'),
        ('Evelynn', 'JeweledGauntlet RabadonsDeathcap'), ('Kaisa', 'GuinsoosRageblade KrakensFury'),
        ('Leona', 'WarmogsArmor ProtectorsVow GargoyleStoneplate'),
        ('AkaliKDA', 'EdgeOfNight RedBuff InfinityEdge'),
        ('Senna', 'SpearOfShojin InfinityEdge Deathblade'), ('Lucian', 'LastWhisper SpearOfShojin InfinityEdge'),
        ('KSante', 'Crownguard GargoyleStoneplate WarmogsArmor'), ('Kayn', 'InfinityEdge GuinsoosRageblade'),
        ('Yone', 'InfinityEdge HandOfJustice EdgeOfNight'), ('Aphelios', 'GuinsoosRageblade KrakensFury LastWhisper'),
        ('Alune', 'BlueBuff VoidStaff Morellonomicon'), ('Gnar', 'GuinsoosRageblade'),
        ('Kayle', 'JeweledGauntlet VoidStaff RedBuff'), ('Yorick', 'WarmogsArmor DragonsClaw BrambleVest'),
        ('Mordekaiser', 'EdgeOfNight GuinsoosRageblade Bloodthirster'),
        ('Ezreal', 'SpearOfShojin InfinityEdge'), ('Zeri', 'SpearOfShojin InfinityEdge LastWhisper'),
        ('Vi', 'SteraksGage Bloodthirster'), ('DrMundo', 'WarmogsArmor DragonsClaw BrambleVest'),
        ('Nunu', 'Morellonomicon IonicSpark AdaptiveHelm'),
    ]
}
ROLE_ITEMS = {
    'tank': 'WarmogsArmor BrambleVest DragonsClaw GargoyleStoneplate SunfireCape SpiritVisage ProtectorsVow SteadfastHeart IonicSpark Evenshroud Crownguard',
    'melee': 'Bloodthirster SteraksGage EdgeOfNight TitansResolve HandOfJustice Quicksilver',
    'ad': 'InfinityEdge LastWhisper Deathblade RedBuff GiantSlayer StrikersFlail',
    'ap': 'JeweledGauntlet RabadonsDeathcap VoidStaff Morellonomicon ArchangelsStaff HextechGunblade',
    'caster': 'SpearOfShojin BlueBuff AdaptiveHelm NashorsTooth',
    'marksman': 'GuinsoosRageblade KrakensFury RedBuff GiantSlayer NashorsTooth',
}
PHASES = {'early': (2, (4, 5)), 'mid': (3, (5, 6, 7)), 'late': (4, (7, 8)), 'cap': (5, (8, 9))}
BASIC_ITEMS = sorted({v for pair, v in RECIPES.items() if set(pair) <= set(BASIC_COMPONENTS)})


def roles(cid):
    role = CHAMPIONS[cid]['role_source']
    if 'Tank' in role:
        return ('tank',)
    kind = 'melee' if 'Fighter' in role or 'Assassin' in role else 'caster' if 'Caster' in role else 'marksman'
    return kind, 'ap' if 'Magic' in role else 'ad'


def utility(unit, item):
    """Marginal holder preference. Preserve slots for synergistic items."""
    if item == 'DA_ThiefsGloves':
        return 3 + unit.star - len(PREFERRED.get(unit.champion, ()))
    matches = sum(item[3:] in ROLE_ITEMS[r].split() for r in roles(unit.champion))
    favorite = item in PREFERRED.get(unit.champion, ())
    return 4*favorite + 2*matches + .45*unit.star + .2*unit.cost - 3*(item in unit.items)


def populate(game, player, comp):
    rng, stage = game.rng, game.stage
    early, mid, late = BOARDS[comp]
    level = player.level
    player.hp = rng.randint({2:80, 3:55, 4:25, 5:5}[stage], {2:100, 3:100, 4:90, 5:70}[stage])
    player.gold = rng.randint(2, {2:32, 3:60, 4:55, 5:48}[stage])
    player.xp = rng.randrange(0, RULES['xp_to_next'][str(level)], 2)
    player.streak = rng.randint(-4, 4)
    core = early if stage == 2 else mid if stage == 3 else late
    max_cost = (2 if level == 4 else 3) if stage == 2 else (3 if level < 7 else 4) if stage == 3 else 5
    flex = [cid for cid, row in CHAMPIONS.items() if row['cost'] <= min(max_cost, 4)
            and cid not in game.unlocks and cid not in core]
    rng.shuffle(flex)
    # Prefer trait-linked substitutes for missing or contested units.
    traits = Counter(t for cid in core for t in CHAMPIONS[cid]['traits'])
    flex.sort(key=lambda c: -sum(traits[t] for t in CHAMPIONS[c]['traits']))
    candidates = []
    for cid in core:
        cost = CHAMPIONS[cid]['cost']
        if cost > max_cost or (cost == 5 and (level < 8 or rng.random() < (.6 if stage == 4 else .22))):
            continue
        if rng.random() > .12:
            candidates.append(cid)
    candidates += list(mid if stage >= 4 else early) + flex
    used = set()
    for cid in candidates:
        if cid in used or CHAMPIONS[cid]['cost'] > max_cost or not game.pool.available[cid]:
            continue
        used.add(cid)
        if cid in game.unlocks:
            player.unlocked.add(cid)
        cost = CHAMPIONS[cid]['cost']
        chance = max(.06, min(.93, .3*stage - .27*(cost-1) - .15))
        star = 2 if rng.random() < chance and game.pool.available[cid] >= 3 else 1
        if comp == 'senna-steel' and stage >= 4 and cid in units('Senna KSante') and game.pool.available[cid] >= 9 and rng.random() < .45:
            star = 3
        unit = game.acquire(player, cid, star=star)
        kind = roles(cid)[0]
        rows = {'tank': (0, 1), 'melee': (0, 1), 'caster': (3, 2), 'marksman': (3, 2)}[kind]
        free = [i for r in rows for i in range(7*r, 7*r+7) if player.slots[i] is None]
        preferred = [i for i in free if i//7 == rows[0]]
        slot = rng.choice(preferred if preferred and rng.random() < .8 else free)
        player.slots[player.slots.index(unit)] = None
        player.slots[slot] = unit
        if len(player.board) == level:
            break
    for cid in rng.sample(flex, rng.randrange(5)):
        if game.pool.available[cid]:
            game.acquire(player, cid)
    game.pool.refresh(game, player)
    # Existing completed items compete for space with newly available loot.
    for _ in range(rng.randint(*{2:(0,1), 3:(1,3), 4:(3,5), 5:(4,7)}[stage])):
        item = rng.choice(BASIC_ITEMS)
        eligible = [u for _, u in player.board if game.can_equip(u, item)]
        if eligible:
            best = max(eligible, key=lambda u: utility(u, item)+rng.random())
            best.items.append(item)


def prior_picks(env, prior):
    """Apply real selection hooks to synthetic boards, without simulating past fights."""
    game = env.game
    current = game.stage, game.round, game.round_index
    for pick, (stage, turn) in enumerate(RULES['augment_rounds'][:prior]):
        game.stage, game.round = stage, turn
        game.round_index = 3 + 7*(stage-2) + turn-1
        for p in game.living_players:
            tier = game.begin_augment_pick(p, pick)
            p.augment_offers = [game.offer_augment(p, tier)]
            game.select_augment(p, 0)
            if not p.alive:
                return False
            while p.choices:
                game.apply(p.index, env.baseline.choose(game, p.index))
            if not game.can_end(p):
                return False
            # Dummify replaces the entire board with a benched grant.
            if not p.board or game.used_team_size(p) > game.team_cap(p):
                game.prepare_board(p)
    game.stage, game.round, game.round_index = current
    return True


def scenario(env, seed, comp, phase, *, turn=None, before_pick=False):
    # A health cost can kill an already low-HP player, or a cap change can
    # require more bench space than a sampled board has. Resample the lobby.
    rng = random.Random(seed)
    for _ in range(32):
        player = make_lobby(env, seed, comp, phase, turn)
        game = env.game
        date = (game.stage, game.round)
        prior = sum((s, r) < date or ((s, r) == date and not before_pick)
                    for s, r in RULES['augment_rounds'])
        if prior_picks(env, prior):
            game.pool.audit(game)
            return player
        seed = rng.getrandbits(62)
    raise RuntimeError('Unable to sample a playable lobby')


def make_lobby(env, seed, comp, phase, turn):
    stage, levels = PHASES[phase]
    game = Match(seed, domain_randomization=False)
    rng = game.rng
    game.phase, game.stage, game.round = 'planning', stage, turn or rng.choice((1, 2, 3, 5, 6))
    game.round_index = 3 + 7*(stage-2) + game.round-1
    game.players, game.pool = [Player(i) for i in range(8)], SharedPool()
    env.game, env.player = game, rng.randrange(8)
    env.steps = env.round_actions = 0
    # Some opponents have already been eliminated by stage five.
    others = [i for i in range(8) if i != env.player]
    eliminated = rng.sample(others, rng.randint(0, 4) if stage == 5 else 0)
    for p in game.players:
        if p.index in eliminated:
            p.hp = 0
            p.placement = 8 - eliminated.index(p.index)
            continue
        p.level = rng.choice(levels)
        populate(game, p, comp if p.index == env.player else rng.choice(list(BOARDS)))
    player = game.players[env.player]
    # Mix random drops with components saved toward a likely holder's build.
    player.items = rng.choices(BASIC_COMPONENTS, k=rng.choice((2, 3, 4)))
    targets = sorted({item for _, u in player.board for item in PREFERRED.get(u.champion, ())
                      if item not in u.items and game.can_equip(u, item)})
    if targets and rng.random() < .35:
        target = rng.choice(targets)
        player.items[:2] = next(pair for pair, result in RECIPES.items() if result == target)
    if rng.random() < .4:
        player.items[:2] = [rng.choice(BASIC_ITEMS)]
    rng.shuffle(player.items)
    return player


def plan(game, player):
    """Search all disjoint crafts and legal holders for up to four loose components."""
    def search(remaining):
        best, moves = 0., []
        for i in remaining:
            first = player.items[i]
            options = [(first, (i,))] if first in BASIC_ITEMS else []
            for j in remaining:
                if j > i:
                    recipe = RECIPES.get(tuple(sorted((first, player.items[j]))))
                    if recipe:
                        options.append((recipe, (i, j)))
            for item, indices in options:
                for slot, unit in player.board:
                    if not game.can_equip(unit, item):
                        continue
                    score = utility(unit, item)
                    unit.items.append(item)
                    try:
                        future, tail = search([j for j in remaining if j not in indices])
                    finally:
                        unit.items.pop()
                    if score + future > best:
                        best, moves = score + future, [(indices, slot)] + tail
        return best, moves
    # Extra loot from prior picks remains visible, but avoid factorial
    # planning over an arbitrarily large inventory.
    return search(list(range(min(4, len(player.items)))))[1]


def generate(env, seed, comp, phase):
    player = scenario(env, seed, comp, phase)
    states, labels = [], []

    def apply(action):
        obs = env.observe()
        aid = env.action_id(action)
        if not obs['action_mask'][aid]:
            raise ValueError(f'Illegal label {action} on seed {seed}')
        states.append({k: obs[k] for k in FIELDS})
        labels.append(aid)
        env.game.apply(env.player, action)
        env.steps += 1
        env.round_actions += 1

    remaining = list(range(len(player.items)))
    for indices, slot in plan(env.game, player):
        ids = [remaining.index(i) for i in indices]
        if len(ids) == 2:
            apply(dict(type='combine', a=ids[0], b=ids[1]))
            item = len(player.items)-1
        else:
            item = ids[0]
        apply(dict(type='equip', item=item, slot=slot))
        for i in indices:
            remaining.remove(i)
    if not labels:
        raise ValueError(f'No item decisions for seed {seed}')
    return episode(states, labels)


def jobs(args):
    """Pick the same boards in the same order regardless of worker count."""
    rng = random.Random(args.seed)
    schedule = [(c, p) for c in BOARDS for p in PHASES
                if args.comp in (None, c) and args.phase in (None, p)]
    for i in range(args.boards):
        if i % len(schedule) == 0:
            rng.shuffle(schedule)
        comp, phase = schedule[i % len(schedule)]
        seed = args.seed + i
        yield args.output / f'{comp}-{phase}-{seed}.npz', seed, comp, phase


@lru_cache(maxsize=1)
def worker_env():
    # Each spawned process owns one Gym wrapper. scenario resets its match.
    return TFTEnv(domain_randomization=False)


def write_board(job, generator):
    path, seed, comp, phase = job
    data = generator(worker_env(), seed, comp, phase)
    save_episode(path, data)
    return len(data['labels']), path.stat().st_size


def results(args, generator):
    write = partial(write_board, generator=generator)
    workers = min(args.workers, args.boards)
    if workers == 1:
        try:
            yield from map(write, jobs(args))
        finally:
            worker_env().close()
            worker_env.cache_clear()
    else:
        with get_context('spawn').Pool(workers) as pool:
            yield from pool.imap_unordered(write, jobs(args))


def run_cli(generator, folder, strategy, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--boards', type=int, default=100)
    parser.add_argument('--workers', '--threads', type=int, default=8,
                        help='parallel processes (default 8, use 1 for serial generation)')
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--output', type=Path, default=ROOT / 'agent/data/bc' / folder)
    parser.add_argument('--comp', choices=BOARDS)
    parser.add_argument('--phase', choices=PHASES)
    args = parser.parse_args()
    if args.boards < 1 or args.workers < 1 or args.seed < 0:
        parser.error('Use positive --boards and --workers and nonnegative --seed')
    args.output.mkdir(parents=True, exist_ok=True)
    # Catch collisions before any workers start writing into an existing folder.
    if any(args.output.glob('*.npz')):
        for path, *_ in jobs(args):
            if path.exists():
                parser.error(f'{path} exists. Use a new --seed or --output.')
    count = written = 0
    with tqdm(total=args.boards, desc=f'{strategy} strategies', unit='board') as progress:
        for actions, size in results(args, generator):
            count += actions
            written += size
            projected = written * args.boards / (progress.n + 1)
            progress.set_postfix_str(f'est. {projected / 1e9:.4g} GB', refresh=False)
            progress.update()
    print(f'{args.boards} boards, {count} {strategy.lower()} actions, {written / 1e9:.4g} GB in {args.output}')


def main():
    run_cli(generate, 'items', 'Item', __doc__)


if __name__ == '__main__':
    main()
