"""Cleanse negative effects without stripping the holder's positive statuses."""
from env.combat.item.helpers import effect, once_threshold
from env.combat.overtime import CC_STATUSES


_DEBUFFS = (*CC_STATUSES, 'burn', 'wound', 'shred', 'sunder', 'mana_reave',
            'weaken', 'weaken_amp', 'vulnerable', 'captivated')


def on_damaged_primary(sim, u, cid, source, amount):
    def trigger(_max_hp):
        magnitudes = u.kernel_state.get('status_effects', {})
        intrinsic = getattr(u.module, 'INTRINSIC_STATUSES', ())
        for key in _DEBUFFS:
            if key in intrinsic:
                continue
            u.status.pop(key, None)
            magnitudes.pop(key, None)
        u.kernel_state.pop('burn', None)
        sim.cc(u, 'untargetable', effect(cid, 'UntargetableDuration', 1))
        ratio = effect(cid, 'MissingHPHeal', 1 if cid == 'DA_EdgeOfNightRadiant' else 0)
        sim.heal(u, (u.stat('max_hp') - u.hp) * ratio)

    once_threshold(sim, u, cid, effect(cid, 'HPPercentageToProcAt'), trigger)

on_deferred_damage = on_damaged_primary
