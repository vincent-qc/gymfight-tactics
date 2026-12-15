"""Shared trait primitives; no champion ability variables become generic stats."""
def distance(a,b):
    from env.combat.engine import distance as f
    return f(a,b)
def traits(u):
    from env.combat.traits import unit_traits
    return unit_traits(u)
def register(u,tid,member,v):
    state=u.traits_state.setdefault(tid,{})
    state.update(member=member,variables=dict(v));return state
def get(u,tid):return u.traits_state.get(tid,{})
def dynamic(sim,u,s,key,value):
    before=s.get('applied_'+key,0)
    if abs(value-before)>1e-10:sim.buff(u,key,value-before)
    s['applied_'+key]=value

def mana(sim,u,value):
    if hasattr(sim,'gain_mana'):return sim.gain_mana(u,value,reason='trait')
    u.mana=min(u.stat('max_mana'),u.mana+value)
def recur(sim,u,tid,period,fn):
    def execute():
        if not u.alive:return
        with sim.rule(f'traits.{tid}.periodic'):
            fn();sim.later(period,execute)
    sim.later(period,execute)
def hp(sim,u,value):
    sim.buff(u,'max_hp',value);u.hp+=value

def percent_hp(sim,u,fraction):
    before=u.stat('max_hp')
    u.traits_state['hp_multiplier']=u.traits_state.get('hp_multiplier',1)+fraction
    u.hp+=max(0,u.stat('max_hp')-before)
