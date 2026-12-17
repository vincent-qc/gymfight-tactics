"""Heartsteel: documented trait rules; unresolved parts are in audit.data.json."""
from env.combat.trait.helpers import *
TRAIT_ID = 'DA_Heartsteel19'

def apply(sim,u,member,v,counts):
    register(u,TRAIT_ID,member,v)
    ids={x.cid for x in sim.living(u.team)}
    mult=1+(v['StanPercentIncrease'] if member else 0)
    if 'DA_Sett19' in ids:hp(sim,u,v['SettHealth']*mult)
    if 'DA_Kayn19' in ids:sim.buff(u,'ad',u.base_ad*v['KaynAD']*mult)
    if 'DA_Ezreal19' in ids:sim.buff(u,'crit',v['EzrealCritChance']*mult)
    if 'DA_KSante19' in ids:sim.buff(u,'armor',v['KSanteArmorMR']*mult);sim.buff(u,'mr',v['KSanteArmorMR']*mult)
    if 'DA_Alune19' in ids:sim.buff(u,'ap',100*v['AluneAP']*mult)
    if 'DA_Yone19' in ids:sim.buff(u,'vamp',v['YoneOmnivamp']*mult)
    if 'DA_Aphelios19' in ids:sim.buff(u,'as',u.definition['base_stats']['attack_speed']*v['ApheliosAS']*mult)
    if 'DA_Sona19' in ids:u.traits_state['heal_shield_received_multiplier']=u.traits_state.get('heal_shield_received_multiplier',1)+v['SonaHealShieldPower']*mult


def upgraded(sim, u):
    """Match bias selections and explicit standalone replay overrides."""
    tier = getattr(sim, 'active_traits', ({}, {}))[u.team].get(TRAIT_ID, {})
    return bool(u.champion_state.get('heartsteel_upgrade')
                or u.champion_state.get('heartsteel_upgraded')
                or u.traits_state.get('heartsteel_upgrade')
                or u.cid in tier.get('upgraded_champions', ()))
