"""Common item primitives. Numeric effects come from pinned canonical source rows."""
from env.combat.items import CATALOG, base_stats, GENERATED_POOLS
def distance(a,b):
    from env.combat.engine import distance as hex_distance
    return hex_distance(a,b)

def effect(cid,key,default=None):
    if default is None:return CATALOG[cid]['effects'][key]
    return CATALOG[cid].get('effects',{}).get(key,default)

def state(u, cid):
    return u.items_state.setdefault('rules', {}).setdefault(getattr(cid, 'state_key', cid), {})
def mana(sim,u,value):
    if hasattr(sim,'gain_mana'):return sim.gain_mana(u,value)
    u.mana=min(u.stat('max_mana'),u.mana+value*u.items_state.get('mana_gain_multiplier',1))
def recur(sim,u,cid,period,fn,delay=None):
    def execute():
        if not u.alive:return
        with sim.rule(f'items.{cid}.periodic'):
            fn()
            sim.later(period,execute)
    sim.later(period if delay is None else delay,execute)

def grant_health_gain(u, before):
    # Damage callbacks run before death resolution. A max HP gain cannot revive a unit.
    if u.hp > 0:
        u.hp += max(0., u.stat('max_hp') - before)

def flat_hp(sim, u, amount):
    before = u.stat('max_hp')
    sim.buff(u, 'max_hp', amount)
    grant_health_gain(u, before)

def base_percent_hp(u, fraction):
    """Static equipment bonuses use star-scaled base health, independent of flat grants."""
    before = u.stat('max_hp')
    u.items_state['base_hp_percent'] = u.items_state.get('base_hp_percent', 0.) + fraction
    grant_health_gain(u, before)

def percent_hp(sim,u,fraction):
    before=u.stat('max_hp')
    u.items_state['hp_multiplier']=u.items_state.get('hp_multiplier',1)+fraction
    grant_health_gain(u, before)

def once_threshold(sim,u,cid,threshold,fn):
    s=state(u,cid)
    if not s.get('triggered') and u.hp<=u.stat('max_hp')*threshold:
        s['triggered']=True;fn()
def dynamic(sim,u,cid,stat,desired):
    s=state(u,cid);key='dynamic_'+stat
    previous=s.get(key,0)
    if abs(desired-previous)>1e-10:sim.buff(u,stat,desired-previous)
    s[key]=desired

def burn(sim,u,cid,target,rate,duration):
    if hasattr(sim,'apply_burn'):return sim.apply_burn(u,target,rate,duration)
    s=state(u,cid);key='burn_'+target.uid;s[key]=sim.t+duration
    sim.cc(target,'wound',duration)
    pending='burn_pending_'+target.uid
    if s.get(pending):return
    s[pending]=True
    def tick():
        if target.alive and sim.t<=s.get(key,0):
            sim.damage(u,target,target.stat('max_hp')*rate,'true',proc=False,label='burn')
            sim.later(1,tick)
        else:s[pending]=False
    sim.later(1,tick)
