"""One temporary roll per combat. Exact champion recommendation lists are unavailable."""


def start_primary(sim, u, cid, original_hp):
    from env.combat import items
    from env.combat.augments import recommended
    from env.combat.traits import unit_traits

    if 'DA_Heavenscale19' not in unit_traits(u) or len(u.items) >= 3:
        return
    # Approximate the missing per-champion lists with the existing role pool.
    pool = [item for item in recommended(u) if not items.unique_conflict(item, u.items)]
    if not pool:
        return
    child = sim.rng.choice(pool)
    u.items.append(child)
    sim.emit('item_grant', u, items=[child], approximation='role_recommendations')
    # items.start snapshots the primary pass but includes generated items in secondary.
    items.apply_stats(sim, u, child)
    items.primary(sim, u, child, original_hp)
