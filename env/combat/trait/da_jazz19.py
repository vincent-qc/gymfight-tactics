"""Jazz: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Jazz19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    from env.combat.traits import RESEARCH
    n=0
    for tid,count in counts.items():
        row=RESEARCH[tid]
        if not row.get('unique') and any(t['minUnits']<=count<=t.get('maxUnits',25000) for t in row['effects']):n+=1
    multiplier = n * (1 + v.get('JazzChampionBonus', 0) if member else 1)
    percent_hp(sim, u, v['JazzHealthPercent'] * multiplier)
    sim.buff(u, 'amp', v['JazzDamageAmp'] * multiplier)
