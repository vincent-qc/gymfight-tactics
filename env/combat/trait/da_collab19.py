"""Collab: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Collab19'

def apply(sim,u,member,v,counts):register(u,TRAIT_ID,member,v)
def trigger(sim,u):
    s=get(u,TRAIT_ID)
    if not s.get('member'):return
    s['instances']=s.get('instances',0)+1;v=s['variables']
    if s['instances']%v['CollabDamageInstancesToTrigger']==0:
        sim.buff(u,'ad',u.base_ad*v['CollabInspiredADAP']);sim.buff(u,'ap',100*v['CollabInspiredADAP'])
        s['inspirations']=s.get('inspirations',0)+1
def on_damage(sim,u,target,amount,label):trigger(sim,u)
def on_damaged(sim,u,source,amount):trigger(sim,u)
