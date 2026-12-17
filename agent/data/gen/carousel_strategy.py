"""Generate one solo Set 19 carousel choice per synthetic BC episode."""
from collections import Counter

from augment_strategy import board, run
from item_strategy import BOARDS, CHAMPIONS, FIELDS, PREFERRED, RECIPES, episode, utility

# Ordered Mobalytics component priorities for the guide slugs in augment_strategy.
PRIORITIES = {
    'firestarter': 'TearOfTheGoddess NeedlesslyLargeRod GiantsBelt SparringGloves',
    'heartsteel': 'GiantsBelt RecurveBow NegatronCloak SparringGloves',
    'senna-steel': 'BFSword SparringGloves TearOfTheGoddess ChainVest GiantsBelt',
    'pentakayle': 'NeedlesslyLargeRod GiantsBelt BFSword ChainVest NegatronCloak',
    'goth-baddie': 'GiantsBelt BFSword SparringGloves NegatronCloak ChainVest',
}


def choose(g, p, comp, rng):
    priorities = {'DA_Component_'+name: 1-.18*i for i, name in enumerate(PRIORITIES[comp].split())}
    copies = Counter(u.champion for u in p.units if u.star == 1)
    core = BOARDS[comp][-1]
    wanted = {it for c in core for it in PREFERRED.get(c, ())}

    def score(index):
        choice = g.carousel[index]
        cid, item = choice['champion'], choice['item']
        products = {item}
        for loose in p.items:
            result = RECIPES.get(tuple(sorted((loose, item))))
            if result:
                products.add(result)
        completion = max((min(1., utility(unit, it)/5) for it in products
                          for _, unit in p.board if g.can_equip(unit, it)
                          and 'Component' not in it), default=0.)
        target = max(priorities.get(item, 0.), float(item in wanted))
        upgrade = 1. if copies[cid] >= 2 else .55 if copies[cid] else .3 if cid in core else 0.
        value = .4*completion + .3*target + .2*upgrade + .1*CHAMPIONS[cid]['cost']/5
        return value, rng.random()

    return max((i for i, option in enumerate(g.carousel) if option), key=score)


def generate(seed):
    env, p, comp, rng = board(seed, 'carousel')
    g = env.game
    g.setup_carousel()
    # Simulate earlier picks in the simulator's HP order. Their exact plans
    # are unknown, so model competition with a mixture of value and random picks.
    while g.carousel_order[0] != p.index:
        other = g.players[g.carousel_order[0]]
        available = [i for i, option in enumerate(g.carousel) if option]
        if rng.random() < .35:
            idx = rng.choice(available)
        else:
            idx = choose(g, other, rng.choice(tuple(BOARDS)), rng)
        g.apply(other.index, dict(type='choose_carousel', index=idx))
    action = dict(type='choose_carousel', index=choose(g, p, comp, rng))
    obs = env.observe()
    return episode([{k: obs[k] for k in FIELDS}], [env.action_id(action)])


if __name__ == '__main__':
    run('carousel', generate)
