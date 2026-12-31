"""Bodyguard: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Bodyguard19'

def update(sim,u):
    s=get(u,TRAIT_ID);v=s['variables']
    active=any(TRAIT_ID in traits(x) for x in sim.living(u.team))
    value=v['BodyguardDefensees' if s['member'] else 'NonBodyguardDefenses'] if active else 0
    dynamic(sim,u,s,'armor',value);dynamic(sim,u,s,'mr',value)
def apply(sim,u,member,v,counts):register(u,TRAIT_ID,member,v);update(sim,u)
def on_tick(sim,u,dt):update(sim,u)


def on_death(sim, u):
    if get(u, TRAIT_ID).get('member'):
        for ally in sim.living(u.team):
            if get(ally, TRAIT_ID):
                update(sim, ally)
