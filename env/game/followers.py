"""Settle one pending Seraphine follower at the next planning phase."""
from env.game.state import CHAMPIONS


def grant_follower(game, p):
    stage = game.stage
    early = (stage, game.round) < (3, 2)
    deposit = 1 if early else 1.5 if stage <= 4 else 2 if stage == 5 else 2.5
    p.add_progress('seraphine_bank', deposit)
    bank = p.progress['seraphine_bank']
    recent = p.progress.get('seraphine_recent', [])
    eligible = {cid: row['cost'] for cid, row in CHAMPIONS.items()
                if 1 <= row['cost'] <= 5 and game.pool.available[cid] and cid not in recent
                and (cid not in game.unlocks or cid in p.unlocked)}

    prices = (0, 1.5, 3, 4, 5, 6)
    chance = .5 if stage <= 3 else .6 if stage == 4 else .75
    choices = []
    if not early and game.rng.random() < chance:
        for slots in (p.board, p.bench):
            choices = sorted({u.champion for _, u in slots if u.champion in eligible
                              and prices[u.cost] <= bank and p.count(u.champion) < (7 if u.cost <= 3 else 2)})
            if choices:
                break
    tailored = bool(choices)
    if not tailored:
        choices = sorted(cid for cid, cost in eligible.items() if not p.has(cid)
                         and (cost == 1 or (not early and bank >= 2 * cost)))
    if not choices:
        return None

    # Relative weights are unknown. Sample uniformly among distinct eligible champions.
    cid = game.rng.choice(choices)
    cost = eligible[cid]
    spent = prices[cost] if tailored else cost
    game.acquire(p, cid, grant=True)
    p.progress['seraphine_bank'] = bank - spent
    p.progress['seraphine_recent'] = (recent + [cid])[-3:]
    game.emit('seraphine_follower', player=p.index, champion=cid, tailored=tailored,
              spent=spent, bank=bank - spent)
    return cid
