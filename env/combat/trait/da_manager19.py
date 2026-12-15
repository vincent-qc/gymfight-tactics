"""Manager: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Manager19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    if not u.initial_state.get('manager_spotlight',False):return
    def bonus():
        sim.buff(u,'ad',u.base_ad*v['ADAP']);sim.buff(u,'ap',100*v['ADAP']);mana(sim,u,v['Mana'])
        u.traits_state['gold_estimate']=u.traits_state.get('gold_estimate',0)+v['Gold']
    bonus();recur(sim,u,TRAIT_ID,v['Interval'],bonus)
