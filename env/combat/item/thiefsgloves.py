"""Documented item rules from pinned canonical sources; see audit.data.json for limits."""
from env.combat.item.helpers import *

def start_primary(sim,u,cid,original_hp):
    from env.combat.items import MODULES
    # Gloves consume all three slots. An observed roll is already in the
    # starting inventory and items.start applies those children directly.
    if cid in u.initial_items and len(u.initial_items)==3:return
    radiant=cid=='DA_ThiefsGlovesRadiant'
    pool=GENERATED_POOLS['radiant' if radiant else 'completed']
    if not radiant:pool=u.kernel_state.get('augment_glove_pool',pool)
    grants=sim.rng.sample(pool,2)
    u.items.extend(grants);sim.emit('item_grant',u,items=grants)
    for child in grants:
        for stat,n in base_stats(child).items():
            if stat=='ad_pct':sim.buff(u,'ad',u.base_ad*n)
            elif stat=='as_pct':sim.buff(u,'as',u.definition['base_stats']['attack_speed']*n)
            elif stat=='mana':mana(sim,u,n)
            else:sim.buff(u,stat,n)
        fn=getattr(MODULES[child],'start_primary',None)
        if fn:
            with sim.rule(f'items.{child}.start_primary'):fn(sim,u,child,original_hp)
