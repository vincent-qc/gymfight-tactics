"""Generate solo planning episodes: python agent/data/gen/economy_strategy.py --boards 100000.

Offline Set 19 heuristics. Board anchors come from item_strategy. Level and
reserve examples adapted from Mobalytics Bling and Blues and Nine at the Disco
(see augment_strategy.GUIDES). Other timings, scores and mix are synthetic.
"""
from collections import Counter
import random

from augment_strategy import run
from item_strategy import BOARDS, CHAMPIONS, FIELDS, RULES, episode, roles, scenario, worker_env

# Sampling weights influence the initial state only. The teacher never sees the
# sampled plan, the true shared pool, future shops or opponent gold.
MIX = ('fast8', 'fast9', 'roll1', 'roll2', 'roll3', 'flex')
WEIGHTS = (30, 15, 10, 15, 20, 10)
OPENERS = {
    'roll1': ('firestarter', 'heartsteel', 'pentakayle'),
    'roll2': ('goth-baddie', 'pentakayle', 'senna-steel'),
    'roll3': ('senna-steel', 'firestarter'),
    'fast9': ('goth-baddie', 'heartsteel'),
    'fast8': ('firestarter', 'pentakayle', 'senna-steel'),
}
COST = {c: row['cost'] for c, row in CHAMPIONS.items()}
CAP = {c: RULES['pool_sizes'][str(cost)] for c, cost in COST.items()}
END = {'type': 'end'}


def setup(seed):
    rng = random.Random(f'economy-{seed}')
    style = rng.choices(MIX, WEIGHTS)[0]
    comp = rng.choice(OPENERS.get(style, tuple(BOARDS)))
    tier = int(style[-1]) if style.startswith('roll') else 0
    phases = {1: ('early', 'mid'), 2: ('mid',), 3: ('mid', 'late')}
    phase = rng.choice(phases.get(tier, ('early', 'mid', 'late', 'late', 'cap')))
    env = worker_env()
    p = scenario(env, rng.getrandbits(62), comp, phase)
    g = env.game
    # Start after item planning with at most one unpaired component.
    p.items[:] = [it for it in p.items if 'Component' in it][:1]
    if g.stage >= 3 and rng.random() < .45:
        p.gold = rng.randint(45, 70)
    if g.stage >= 3 and rng.random() < .2:
        p.hp = rng.randint(8, 34)
    # Seed pairs and partially completed rerolls using actual available copies.
    candidates = [u for _, u in p.board if u.star < 3 and (not tier or u.cost == tier)]
    if candidates and (tier or rng.random() < .55):
        cid = rng.choice(candidates).champion
        goal = rng.randint(4, 8) if tier else 2
        while p.count(cid) < goal and len(p.bench) < 9 and g.pool.available[cid]:
            g.acquire(p, cid)
    if rng.random() < .15:
        for cid in rng.sample(list(COST), len(COST)):
            if len(p.bench) >= 8:
                break
            if cid not in g.unlocks and COST[cid] <= g.stage and not p.has(cid) and g.pool.available[cid]:
                g.acquire(p, cid)
    return env, p


def strength(u):
    return u.cost + 2.5*(u.star-1) + 1.5*len(u.items)


def infer(g, p):
    field = {u.champion for _, u in p.board}
    def fit(name):
        early, mid, late = BOARDS[name]
        current = (early, mid, late)[min(2, g.stage-2)]
        return 2*len(field.intersection(current)) + len(field.intersection(late))
    comp = max(BOARDS, key=fit)
    early, mid, late = BOARDS[comp]
    core = set(late)
    if g.stage <= 3:
        core.update(mid)
    if g.stage == 2:
        core.update(early)
    # Estimate remaining copies using visible holdings only.
    seen = Counter()
    for other in g.living_players:
        for u in other.units:
            seen[u.champion] += u.copies
    left = {c: max(0, CAP[c]-seen[c]) for c in COST}
    targets = [c for c in sorted(field) if COST[c] <= 3 and 4 <= p.count(c) < 9
               and left[c] >= 9-p.count(c)]
    carry = max(targets, key=p.count, default=None)
    return comp, core, carry, left


def hit_chance(level, left, wanted):
    # Approximate five independent draws. Ignore hidden shops and unlock weights.
    odds = RULES['shop_odds'][str(level)]
    total = Counter()
    for c, n in left.items():
        total[min(COST[c], 5)] += n
    slot = sum(odds[min(COST[c], 5)-1]*left[c]/max(1, total[min(COST[c], 5)])
               for c in wanted)/sum(odds)
    return 1-(1-slot)**RULES['shop_size']


def field_move(g, p, core):
    # Use a newly purchased slot or upgrade a weak, unequipped placeholder.
    field = {u.champion for _, u in p.board}
    bench = [(src, u) for src, u in p.bench if u.champion not in field]
    if not bench:
        return None
    value = lambda u: strength(u) + 1.5*(u.champion in core)
    src, u = max(bench, key=lambda pair: value(pair[1]))
    rows = (0, 1, 2, 3) if roles(u.champion)[0] in ('tank', 'melee') else (3, 2, 1, 0)
    if g.used_team_size(p) < g.team_cap(p):
        for row in rows:
            for col in (3, 2, 4, 1, 5, 0, 6):
                dst = row*7+col
                if not p.slots[dst] and g.can_move(p, src, dst):
                    return dict(type='move', source=src, target=dst)
    options = [(dst, v) for dst, v in p.board if not v.items and v.champion not in core
               and value(u) > value(v)+1 and g.can_move(p, src, dst)]
    if options:
        dst, _ = min(options, key=lambda pair: value(pair[1]))
        return dict(type='move', source=src, target=dst)


def decide(g, p, plan):
    comp, core, carry, left = plan
    if carry and p.count(carry) >= 9:
        carry = None
    move = field_move(g, p, core)
    if move:
        return move
    counts = Counter()
    traits = Counter()
    for u in p.units:
        counts[u.champion] += u.copies
    for _, u in p.board:
        traits.update(CHAMPIONS[u.champion]['traits'])
    weak = sum(u.star == 1 for _, u in p.board) >= .6*len(p.board)
    urgent = p.hp <= 25 or (p.hp < 45 and (weak or p.streak <= -3))
    interest = min(5, p.gold//10)
    spare = [(i, u) for i, u in p.bench if u.star == 1 and not u.items
             and u.champion != carry and (u.champion not in core or counts[u.champion] > 3)]
    sale = min(spare, key=lambda pair: (counts[pair[1].champion] == 2, pair[1].cost), default=None)
    buys = []
    for i, c in enumerate(p.shop):
        if not c or counts[c] >= (9 if c == carry else 3):
            continue
        merge = counts[c] % 3 == 2
        synergy = sum(traits[t] > 0 for t in CHAMPIONS[c]['traits'])
        benefit = (6*merge + 4*(c == carry) + 2*(c in core) + 1.4*(counts[c] == 1)
                   + .45*synergy + .4*(COST[c] >= 4))
        loses_interest = (p.gold-COST[c])//10 < interest
        score = benefit - .18*COST[c] - 1.25*(loses_interest and not urgent)
        if score > 1.25 and not g.shop_disabled(p):
            if g.can_buy(p, i):
                buys.append((score, i))
            elif sale and score > 3 and p.gold+sale[1].sell_value >= COST[c]:
                return dict(type='sell', slot=sale[0])
    if buys:
        return dict(type='buy', index=max(buys)[1])

    # Slow roll near the relevant shop odds peak. Fast boards prioritize
    # level 8 on 4-2 and only push 9 with a stable board or a strong economy.
    target = 4 + int(g.round >= 5) if g.stage == 2 else 6 + int(g.round >= 5)
    if g.stage >= 4:
        target = 7 + int(g.stage > 4 or g.round >= 2)
        if g.stage >= 5 and (comp in ('goth-baddie', 'heartsteel') or not weak):
            target = 9
    if carry:
        target = min(target, 4+COST[carry])
    if p.level < target:
        missing = RULES['xp_to_next'][str(p.level)]-p.xp
        price = g.xp_price(p)
        cost = ((missing+RULES['xp_amount']-1)//RULES['xp_amount'])*price
        reserve = 0 if urgent or p.streak >= 3 else (0, 0, 4, 10, 12, 10)[g.stage]
        if p.gold >= cost+reserve and (p.bench or p.gold >= cost+4):
            return dict(type='buy_xp')

    wanted = {c for c in core if counts[c] < 3 and (counts[c] or COST[c] >= g.stage-1)}
    if carry:
        wanted.add(carry)
    chance = hit_chance(p.level, left, wanted)
    reserve = 50
    if urgent:
        reserve = 0
    elif carry and counts[carry] >= 7:
        reserve = 20
    elif not carry and g.stage >= 4 and weak and p.level >= 8:
        reserve = 25
    ready = urgent or p.level >= target or p.gold >= 65
    if (not g.shop_disabled(p) and len(p.bench) < 9 and
            (p.free_rerolls or (ready and chance >= .08 and p.gold >= reserve+RULES['reroll_cost']+3))):
        return dict(type='reroll')
    if interest < 5:
        need = (interest+1)*10-p.gold
        disposable = [(i, u) for i, u in spare if counts[u.champion] != 2]
        if sum(u.sell_value for _, u in disposable) >= need:
            return dict(type='sell', slot=min(disposable, key=lambda pair: abs(pair[1].sell_value-need))[0])
    return END


def generate(seed):
    env, p = setup(seed)
    g = env.game
    plan = infer(g, p)
    states, labels = [], []
    for step in range(env.max_actions_per_round):
        action = END if step == env.max_actions_per_round-1 else decide(g, p, plan)
        obs = env.observe()
        aid = env.action_id(action)
        if not obs['action_mask'][aid]:
            raise ValueError(f'Illegal action {action} for seed {seed}, step {step}')
        states.append({k: obs[k] for k in FIELDS})
        labels.append(aid)
        g.apply(p.index, action)
        env.steps += 1
        env.round_actions += 1
        if action['type'] == 'end':
            break
    g.pool.audit(g)
    return episode(states, labels)


if __name__ == '__main__':
    run('economy', generate)
