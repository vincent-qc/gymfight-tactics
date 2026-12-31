"""Heartsteel team bonuses and the selected emblem holder's Bias effect."""
from env.combat.trait.helpers import hp, register

TRAIT_ID = 'DA_Heartsteel19'
EMBLEM = 'DA_Heartsteel19_Emblem'


def apply(sim, u, member, v, counts):
    from env.combat.items import CATALOG

    register(u, TRAIT_ID, member, v)
    team = sim.living(u.team)
    active = {x.cid for x in team}
    if any(EMBLEM in x.items for x in team):
        active.add(EMBLEM)
    mult = 1 + (v['StanPercentIncrease'] if member else 0)
    # Interpret "every Heartsteel bonus" as one separate grant of the
    # complete base package, independent of which team bonuses are active.
    bias = CATALOG[EMBLEM]['effects']['BiasStatPercentage'] if EMBLEM in u.items and upgraded(sim, u) else 0

    def amount(source, key):
        return v[key] * (bias + (mult if source in active else 0))

    health = amount('DA_Sett19', 'SettHealth')
    if health:
        hp(sim, u, health)
    resist = amount('DA_KSante19', 'KSanteArmorMR')
    for stat, value in (
        ('ad', u.base_ad * amount('DA_Kayn19', 'KaynAD')),
        ('crit', amount('DA_Ezreal19', 'EzrealCritChance')),
        ('armor', resist), ('mr', resist),
        ('ap', 100 * amount('DA_Alune19', 'AluneAP')),
        ('vamp', amount('DA_Yone19', 'YoneOmnivamp')),
        ('as', u.base_as * amount('DA_Aphelios19', 'ApheliosAS')),
        ('durability', amount(EMBLEM, 'EmblemDurability')),
    ):
        if value:
            sim.buff(u, stat, value)
    healing = amount('DA_Sona19', 'SonaHealShieldPower')
    if healing:
        key = 'heal_shield_received_multiplier'
        u.traits_state[key] = u.traits_state.get(key, 1) + healing


def upgraded(sim, u):
    """Match bias selections and explicit standalone replay overrides."""
    tier = getattr(sim, 'active_traits', ({}, {}))[u.team].get(TRAIT_ID, {})
    return bool(u.champion_state.get('heartsteel_upgrade')
                or u.champion_state.get('heartsteel_upgraded')
                or u.traits_state.get('heartsteel_upgrade')
                or u.cid in tier.get('upgraded_champions', ()))
