"""Trickshot: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Trickshot19'

def apply(sim,u,member,v,counts):register(u,TRAIT_ID,member,v)
def on_damage(sim,u,target,amount,label):
    s=get(u,TRAIT_ID)
    if not s.get('member') or label not in ('attack','ability','passive'):return
    v = s['variables']
    previous = target
    used = {target.uid}
    value = u.kernel_state['ricochet_base']
    kind = u.kernel_state['last_damage_kind']
    for _ in range(int(v['NumRichochets'])):
        targets = [x for x in sim.nearest(u, for_attack=label == 'attack') if x.uid not in used]
        if not targets:
            break
        other = min(targets, key=lambda x: (distance(previous.pos, x.pos), x.uid))
        used.add(other.uid)
        value *= v['RichochetDamage']
        sim.damage(u, other, value, kind, proc=False, label='ricochet')
        previous = other

def on_attack(sim,u,target):pass
