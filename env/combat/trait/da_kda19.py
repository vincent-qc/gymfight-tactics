"""K/DA: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_KDA19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if not member:return
    total=sum(x.star for x in sim.living(u.team) if TRAIT_ID in traits(x))
    count=counts[TRAIT_ID];boost=v['PreviousTraitBoost'] if count>=10 else 1
    u.stats['max_mana']*=1-v['ManaReduction']*boost
    def song():
        if count>=5:sim.shield(u,u.stat('max_hp')*v['MaxHealthShield']*boost,v['ShieldDuration'])
        if count>=7:
            bonus=u.definition['base_stats']['attack_speed']*v['DecayingAS']*boost
            sim.buff(u,'as',bonus)
            def fade():sim.buff(u,'as',-bonus/16)
            for n in range(1,17):sim.later(n*v['ASDuration']/16,fade)
        leaders=sorted([x for x in sim.living(u.team) if TRAIT_ID in traits(x)],key=lambda x:x.uid)
        lead=bool(leaders) and leaders[0] is u
        if lead and count>=13:
            for target in sim.enemies(u):sim.cc(target,'stun',v['StunDuration'])
        if lead and count>=15:
            for target in sim.enemies(u):sim.dot(u,target,target.stat('max_hp')*v['PercentMaxHealthDamage'],v['DamageOverSeconds'],'magic')
    song();sim.later(v['MidCombatTrigger'],song)
