"""Additional combat effects of Set 19 emblems. Trait counting is separate."""
from env.combat.item.helpers import effect, mana, state


def start_primary(sim, u, cid, original_hp):
    if cid == 'DA_Juggernaut19_Emblem':
        sim.cc(u, 'immune', effect(cid, 'UnstoppableDuration'))
        u.items_state['amp_per_1000_hp'] = effect(cid, 'DamageAmpPer1000Health')
    elif cid == 'DA_Bodyguard19_Emblem':
        u.items_state['resist_conversion'] = effect(cid, 'ResistConversionRatio')
    elif cid == 'DA_Choreographer19_Emblem':
        if u.pos[0] in (2, 3, 4, 5):
            key = 'heal_shield_received_multiplier'
            u.items_state[key] = u.items_state.get(key, 1) + effect(cid, 'IncomingHealShieldBonus')
        else:
            sim.buff(u, 'as', u.base_as * effect(cid, 'BackAttackSpeedMultiplierMinusOne'))
            # Use the same movement conversion as Mittens.
            key = 'move_speed_multiplier'
            u.items_state[key] = u.items_state.get(key, 1) * (1 + effect(cid, 'BackMovementSpeedBonus') / 500)


def on_cast_primary(sim, u, cid, mana_spent):
    if cid == 'DA_Manager19_Emblem' and mana_spent:
        ally = next((v for v in sim.allies(u) if v.initial_state.get('manager_spotlight')), None)
        if ally is not None:
            mana(sim, ally, mana_spent * effect(cid, 'EmblemMaxManaPercent'))


def on_kill_secondary(sim, u, cid, target):
    if cid == 'DA_Arcanist19_Emblem':
        mana(sim, u, effect(cid, 'ManaOnKill'))


def on_attack_primary(sim, u, cid, target):
    if cid == 'DA_Swiftstriker19_Emblem':
        # Stage table from https://beta.tft.tools/info/items
        amount = (12, 12, 22, 33, 42, 50)[min(6, max(1, sim.stage)) - 1]
        for victim, scale in getattr(u, '_item_hits', ((target, 1),)):
            sim.damage(u, victim, amount * scale, 'true', proc=False, label='item')
    elif cid == 'DA_Frontman19_Emblem':
        interval = effect(cid, 'EmpoweredAttackCadence')
        period = int(sim.t / interval)
        tracker = state(u, cid)
        if period > tracker.get('period', 0):
            tracker['period'] = period
            amount = u.stat('max_hp') * effect(cid, 'PercentHealthDamage')
            sim.damage(u, target, amount, 'magic', proc=False, label='item')


def on_damage_primary(sim, u, cid, target, amount, label):
    if cid == 'DA_Virtuosos19_Emblem' and label == 'ability':
        sim.cc(target, 'captivated', effect(cid, 'CaptivateDuration'), source=u)


def modify_outgoing_damage(sim, u, cid, target, value, kind, label):
    if cid == 'DA_Mosher19_Emblem':
        missing = max(0, 1 - target.hp / target.stat('max_hp'))
        return value * (1 + missing * effect(cid, 'EnemyHealthBasedDamageIncrease'))
    return value
